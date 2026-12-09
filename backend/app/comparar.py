# backend/app/comparar.py
"""
¿En qué juega distinto un modelo nuevo? Rápido; LENTO solo con simulaciones > 0.
Se lanza desde la web: POST /informes/comparacion.

Una red de valor no puede explicar sus decisiones, pero sí se puede ver DÓNDE
decide distinto: en cada tirada con decisión de tus partidas reales (tuyas y del
rival) se juega la tirada entera con cada modelo (sin buscar, como en el
entrenamiento) y se comparan los finales que elige cada uno. Cada partida se
revisa en un proceso con los dos modelos cargados (paralelo.pool_map).

Rasgos medidos en cada discrepancia, desde quien decide: come (fichas rivales que
come), avance (casillas), riesgo (fichas que espera perder en la próxima tirada
rival), bloqueos propios, pasillo (fichas en el pasillo o la meta) y fuera (fichas
fuera de casa).

Con simulaciones > 0, las discrepancias que el nuevo ve más claras (como mucho
`maximo`) se juegan N veces desde los dos finales con LOS MISMOS dados: así se
sabe quién tenía razón y con qué rasgos acierta. El juez es la IA de `judge` contra
sí misma (por defecto, el nuevo: algo de ventaja de casa).

Las jugadas de cada ejemplo ("nuevo" y "viejo") van como lista de pasos
(analizar.step_json): los textos los compone el frontend.
"""

import sys
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

from . import archivo, paralelo
from .ai.agent import Agent, position_key
from .ai.features import OWN_PATH_CELLS, capture_risk, own_slot
from .ai.features import progress as advance
from .analizar import compare, step_json
from .engine.engine import Action, TurnState, play
from .engine.rules import get_blockade_positions
from .engine.state import GameState
from .replay import walk
from .reportes import mean_margin
from .simulacion import simulate

NEW, OLD = "nuevo", "viejo"
MIN_DELTA = 1e-6
SEED_STRIDE = 100_003
TRAITS = ("come", "avance", "riesgo", "bloqueos", "pasillo", "fuera")

Traits = Dict[str, float]
Ending = Tuple[TurnState, Tuple[Action, ...], float]


def _at_home(game: GameState, player: str) -> int:
    return sum(p.position == "home" for p in game.player_pieces(player))


def traits(before: TurnState, end: TurnState, player: str) -> Traits:
    """Cómo queda `player` al terminar la tirada, en cosas que se entienden sin la red."""
    game = end.game
    rival = game.opponent(player)
    mine = game.player_pieces(player)
    return {
        "come": _at_home(game, rival) - _at_home(before.game, rival),
        "avance": advance(game, player) - advance(before.game, player),
        "riesgo": 0.0 if game.is_game_over else sum(capture_risk(game, player).values()),
        "bloqueos": len(get_blockade_positions(mine)),
        "pasillo": sum(own_slot(p.position, player) > OWN_PATH_CELLS for p in mine),
        "fuera": sum(p.position != "home" for p in mine),
    }


@dataclass(frozen=True)
class Disagreement:
    game_id: str
    entry: dict
    turn: TurnState
    new_end: TurnState
    new_actions: Tuple[Action, ...]
    old_end: TurnState
    old_actions: Tuple[Action, ...]
    gap: float
    delta: Traits

    @property
    def player(self) -> str:
        return self.turn.game.current_player


def _best(options: Sequence[Ending]) -> Ending:
    return max(options, key=lambda option: option[2])


def disagreement(new: Agent, old: Agent, game_id: str, entry: dict, turn: TurnState) -> Optional[Disagreement]:
    """Cómo difieren los dos modelos en esta tirada; None si eligen el mismo final."""
    new_options = new.roll_options(turn)
    new_end, new_actions, _ = _best(new_options)
    old_end, old_actions, _ = _best(old.roll_options(turn))
    if position_key(new_end) == position_key(old_end):
        return None
    values = {position_key(end): value for end, _, value in new_options}
    player = turn.game.current_player
    mine, theirs = traits(turn, new_end, player), traits(turn, old_end, player)
    return Disagreement(
        game_id=game_id,
        entry=entry,
        turn=turn,
        new_end=new_end,
        new_actions=new_actions,
        old_end=old_end,
        old_actions=old_actions,
        gap=values[position_key(new_end)] - values[position_key(old_end)],
        delta={key: mine[key] - theirs[key] for key in mine},
    )


def decisions(path: str) -> List[Tuple[str, dict, TurnState]]:
    """(id de la partida, entrada "tirada", estado al decidir) de cada tirada con decisión."""
    data = archivo.load(path)
    try:
        steps = list(walk(data))
    except (ValueError, KeyError) as exc:
        print(f"\n  Salto {path}: {exc}", file=sys.stderr)
        return []
    game_id = data.get("id", "")
    return [(game_id, s.entry, s.after) for s in steps if s.entry["tipo"] == "tirada" and s.after.pending is not None]


def compare_game(path: str) -> Tuple[int, List[Disagreement]]:
    """(tiradas con decisión, discrepancias) de UNA partida, con los dos modelos del proceso."""
    new, old = paralelo.child_agent(0), paralelo.child_agent(1)
    found = []
    total = 0
    for game_id, entry, turn in decisions(path):
        total += 1
        d = disagreement(new, old, game_id, entry, turn)
        if d is not None:
            found.append(d)
    return total, found


def _steps(turn: TurnState, actions: Sequence[Action]) -> List[dict]:
    """Las jugadas de una tirada, en orden, como datos."""
    steps = []
    for action in actions:
        steps.append(step_json(turn, action))
        turn = play(turn, action)
    return steps


def _more(value: float) -> bool:
    return value > MIN_DELTA


def _less(value: float) -> bool:
    return value < -MIN_DELTA


def _style(found: Sequence[Disagreement]) -> List[dict]:
    n = len(found)
    rows = []
    for key in TRAITS:
        values = [d.delta[key] for d in found]
        rows.append({
            "rasgo": key,
            "mas": sum(map(_more, values)) / n,
            "menos": sum(map(_less, values)) / n,
            "media": sum(values) / n,
        })
    return rows


def _example(d: Disagreement) -> dict:
    return {
        "partida": d.game_id,
        "hora": d.entry["hora"],
        "mia": d.entry["esMio"],
        "dados": d.entry["dados"],
        "ventaja": d.gap,
        "nuevo": _steps(d.turn, d.new_actions),
        "viejo": _steps(d.turn, d.old_actions),
        "rasgos": d.delta,
    }


def _cell(group: Sequence[float]) -> Optional[dict]:
    if not group:
        return None
    mean, margin = mean_margin(group)
    return {"media": mean, "margen": margin, "discrepancias": len(group)}


def _by_trait(key: str, chosen: Sequence[Disagreement], diffs: Sequence[float]) -> dict:
    return {
        "rasgo": key,
        "mas": _cell([diff for d, diff in zip(chosen, diffs) if _more(d.delta[key])]),
        "menos": _cell([diff for d, diff in zip(chosen, diffs) if _less(d.delta[key])]),
    }


def _simulation(
    chosen: Sequence[Disagreement], judge: str, simulations: int, seed: int, processes: Optional[int],
) -> dict:
    jobs = []
    for i, d in enumerate(chosen):
        first = seed + i * SEED_STRIDE
        jobs += [((i, NEW), d.new_end, d.player, first), ((i, OLD), d.old_end, d.player, first)]
    wins, cut = simulate(jobs, simulations, judge, processes)

    new_side = [compare(wins[(i, NEW)], wins[(i, OLD)]) for i in range(len(chosen))]
    old_side = [compare(wins[(i, OLD)], wins[(i, NEW)]) for i in range(len(chosen))]
    diffs = [c.diff for c in new_side]
    mean, margin = mean_margin(diffs)
    return {
        "discrepancias": len(chosen),
        "simulaciones": simulations,
        "cortadas": cut,
        "juez": judge,
        "ventajaMedia": mean,
        "margen": margin,
        "claramenteNuevo": sum(c.clearly_better for c in new_side),
        "claramenteViejo": sum(c.clearly_better for c in old_side),
        "porRasgo": [_by_trait(key, chosen, diffs) for key in TRAITS],
    }


def compare_models(
    paths: Sequence[str],
    new_path: str,
    old_path: str,
    examples: int = 10,
    simulations: int = 0,
    maximum: int = 100,
    judge: Optional[str] = None,
    seed: int = 0,
    processes: Optional[int] = None,
) -> dict:
    results = dict(paralelo.pool_map(compare_game, paths, models=(new_path, old_path), workers=processes))
    found: List[Disagreement] = []
    total = 0
    for path in paths:
        count, disagreements = results[path]
        total += count
        found += disagreements
    if not total:
        raise ValueError("Ninguna partida tiene tiradas con decisión")

    ranked = sorted(found, key=lambda d: d.gap, reverse=True)
    return {
        "nuevo": new_path,
        "viejo": old_path,
        "partidas": len(paths),
        "tiradas": total,
        "discrepancias": len(found),
        "estilo": _style(found) if found else [],
        "ejemplos": [_example(d) for d in ranked[:examples]],
        "simulacion": (
            _simulation(ranked[:maximum], judge or new_path, simulations, seed, processes)
            if found and simulations > 0 else None
        ),
    }