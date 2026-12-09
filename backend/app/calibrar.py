# backend/app/calibrar.py
"""
¿Dice la verdad el medidor? (informe LENTO: simula partidas). En posiciones de
tus partidas (justo antes de cada tirada) compara la P(ganar) que daba la IA con
el % de victorias real al jugar cada posición N veces hasta el final (IA contra
IA, dados al azar). Se lanza desde la web: POST /informes/calibracion.

sesgo = medidor − real. Positivo: la IA se cree mejor de lo que está.
Ojo: "real" es IA contra IA; contra rivales humanos que juegan peor, tu
probabilidad de verdad es mayor que la del medidor. Fíjate en promedios.

`cortadas` = simulaciones que se cortaron sin ganador (no debería pasar).
"""

from dataclasses import dataclass
from typing import List, Sequence, Tuple

from . import archivo
from .ai.agent import Agent
from .ai.features import META_SLOT, OWN_PATH_CELLS, own_slot
from .engine.engine import TurnState
from .replay import walk
from .reportes import LANE_GROUPS, mean_margin, proportion_margin, require_agent
from .simulacion import simulate

TOP = 15
SEED_STRIDE = 100_003
BUCKETS = ((0.0, 0.2), (0.2, 0.4), (0.4, 0.6), (0.6, 0.8), (0.8, 1.01))
Pair = Tuple[float, float]


@dataclass(frozen=True)
class Sample:
    game_id: str
    number: int
    hora: str
    turn: TurnState
    me: str
    estimate: float

    @property
    def in_lane(self) -> int:
        slots = (own_slot(p.position, self.me) for p in self.turn.game.player_pieces(self.me))
        return sum(OWN_PATH_CELLS < s < META_SLOT for s in slots)


def load_samples(path: str, agent: Agent, every: int) -> List[Sample]:
    data = archivo.load(path)
    me = data["yo"]
    game_id = data.get("id", "")
    waiting = [s for s in walk(data) if s.after.pending is None and not s.after.game.is_game_over]
    return [
        Sample(game_id, s.number, s.entry["hora"], s.after, me, agent.position_value(s.after, me))
        for s in waiting[::every]
    ]


def _bucket(pairs: Sequence[Pair], low: float, high: float) -> List[Pair]:
    return [p for p in pairs if low <= p[0] < high]


def _stats(pairs: Sequence[Pair]) -> dict:
    n = len(pairs)
    if not n:
        return {"posiciones": 0, "medidor": None, "real": None, "sesgo": None, "errorMedio": None, "margen": None}
    estimate = sum(e for e, _ in pairs) / n
    real, margin = mean_margin([r for _, r in pairs])
    return {
        "posiciones": n,
        "medidor": estimate,
        "real": real,
        "sesgo": estimate - real,
        "errorMedio": sum(abs(e - r) for e, r in pairs) / n,
        "margen": margin,
    }


def _worst(sample: Sample, pair: Pair, simulations: int) -> dict:
    estimate, real = pair
    return {
        "partida": sample.game_id,
        "numero": sample.number,
        "hora": sample.hora,
        "pasillo": sample.in_lane,
        "medidor": estimate,
        "real": real,
        "margen": proportion_margin(real, simulations),
    }


def calibrate(paths: Sequence[str], model_path: str, simulations: int, every: int, seed: int) -> dict:
    agent = require_agent(model_path, depth=1)
    samples: List[Sample] = []
    for path in paths:
        try:
            samples += load_samples(path, agent, every)
        except (ValueError, KeyError):
            continue
    if not samples:
        raise ValueError("No hay posiciones que calibrar")

    jobs = [(i, s.turn, s.me, seed + i * SEED_STRIDE) for i, s in enumerate(samples)]
    wins, cut = simulate(jobs, simulations, model_path)
    pairs = [(s.estimate, sum(wins[i]) / len(wins[i])) for i, s in enumerate(samples)]
    worst = sorted(range(len(samples)), key=lambda i: abs(pairs[i][0] - pairs[i][1]), reverse=True)[:TOP]
    return {
        "posiciones": len(samples),
        "partidas": len({s.game_id for s in samples}),
        "simulaciones": simulations,
        "cortadas": cut,
        "total": _stats(pairs),
        "porPasillo": [
            {"grupo": label, **_stats([p for p, s in zip(pairs, samples) if test(s.in_lane)])}
            for label, test in LANE_GROUPS
        ],
        "porTramo": [
            {"desde": low, "hasta": min(high, 1.0), **_stats(_bucket(pairs, low, high))}
            for low, high in BUCKETS
        ],
        "peores": [_worst(samples[i], pairs[i], simulations) for i in worst],
    }