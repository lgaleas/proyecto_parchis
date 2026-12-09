# backend/app/analizar.py
"""
Revisa UNA partida guardada (informe LENTO: simula): en cada tirada tuya en la
que había algo que decidir, compara cómo la jugaste con las mejores alternativas.
Se lanza desde la web: POST /informes/partidas/{id}/analisis.

La unidad es la TIRADA COMPLETA, igual que decide la IA: "R1 +4 y luego R4 +5" es
una sola línea aunque se registrara paso a paso. Varias formas de jugar que acaban
en la misma posición cuentan como una.

Para cada línea:
- ia: el valor que le dio la IA al decidir (misma profundidad que la web);
- simulado: % de victorias jugando N partidas hasta el final desde cómo queda la
  tirada, con dados al azar e IA contra IA.
- jugada: la lista de pasos (step_json); los textos los compone el frontend.

Todas las líneas de una tirada se simulan con LOS MISMOS dados (la partida i usa la
semilla i en todas): la diferencia se debe a la jugada y no a la suerte.
`mejor` = otra línea gana al menos 2 puntos, incluso contando el margen de error (95%).
El resultado se guarda junto a la partida (*.analisis.json, que se mueve con ella).
`cortadas` = simulaciones sin ganador (no debería pasar).

Límite: las simulaciones suponen que el rival juega como la IA.
"""

import math
from dataclasses import dataclass
from typing import Dict, Hashable, List, Optional, Sequence, Tuple

from . import archivo
from .ai.agent import Line, RollAnalysis, position_key
from .engine.engine import Action, TurnState
from .replay import RollDecision, rolls
from .reportes import Z95, proportion_margin, require_agent
from .session import options_for
from .simulacion import simulate

MIN_GAIN = 0.02
SEED_STRIDE = 100_003


@dataclass(frozen=True)
class Comparison:
    rate: float
    margin: float
    diff: float
    diff_margin: float

    @property
    def clearly_better(self) -> bool:
        return self.diff - self.diff_margin > 0 and self.diff >= MIN_GAIN


def compare(wins: Sequence[float], baseline: Sequence[float]) -> Comparison:
    n = len(wins)
    rate = sum(wins) / n
    diffs = [a - b for a, b in zip(wins, baseline)]
    mean = sum(diffs) / n
    variance = sum((d - mean) ** 2 for d in diffs) / (n - 1) if n > 1 else 0.0
    return Comparison(
        rate=rate,
        margin=proportion_margin(rate, n),
        diff=mean,
        diff_margin=Z95 * math.sqrt(variance / n),
    )


@dataclass(frozen=True)
class Candidate:
    line: Line
    chosen: bool


def candidates(analysis: RollAnalysis, end: TurnState, limit: int) -> List[Candidate]:
    """Una línea por posición final: las `limit` mejores según la IA y, siempre, la que se jugó."""
    chosen_key = position_key(end)
    unique: Dict[Hashable, Line] = {}
    for line in analysis.lines:
        unique.setdefault(line.key, line)
    if chosen_key not in unique:
        raise ValueError("La tirada jugada no aparece entre las posibles (¿cambiaron las reglas?)")
    keys = list(unique)[:limit]
    if chosen_key not in keys:
        keys.append(chosen_key)
    return [Candidate(unique[key], key == chosen_key) for key in keys]


def step_json(before: TurnState, action: Action) -> dict:
    """Un paso de una jugada como datos (la web compone el texto): qué ficha, de dónde a dónde y por dónde pasa."""
    option = next(o for o in options_for(before) if o.action == action)
    return {
        "ficha": action.piece_id,
        "origen": option.origin,
        "destino": option.destination,
        "pasos": option.steps,
        "esBono": action.die_num is None,
        "captura": option.captured_id,
        "camino": list(option.path),
    }


def line_json(line: Line) -> List[dict]:
    return [step_json(before, action) for before, action in line.steps]


def report(decision: RollDecision, options: List[Candidate], wins: Dict[Tuple[int, int], List[float]]) -> dict:
    chosen = next(i for i, c in enumerate(options) if c.chosen)
    baseline = wins[(decision.number, chosen)]
    rows = []
    for i, candidate in enumerate(options):
        c = compare(wins[(decision.number, i)], baseline)
        rows.append({
            "jugada": line_json(candidate.line),
            "elegida": candidate.chosen,
            "ia": candidate.line.value,
            "simulado": c.rate,
            "margen": c.margin,
            "diferencia": c.diff,
            "margenDiferencia": c.diff_margin,
            "mejor": not candidate.chosen and c.clearly_better,
        })
    rows.sort(key=lambda r: r["simulado"], reverse=True)
    return {
        "numero": decision.number,
        "hora": decision.entry["hora"],
        "dados": decision.entry["dados"],
        "opciones": rows,
    }


def analyze_game(
    path: str,
    model_path: str,
    simulations: int = 500,
    wanted: Optional[Sequence[int]] = None,
    lines: int = 6,
    depth: int = 2,
    seed: int = 0,
    processes: Optional[int] = None,
) -> dict:
    data = archivo.load(path)
    agent = require_agent(model_path, depth)
    numbers = set(wanted or ())
    decisions = [d for d in rolls(data) if not numbers or d.number in numbers]

    studied = []
    for decision in decisions:
        options = candidates(agent.analyze(decision.turn), decision.end, lines)
        if len(options) > 1:
            studied.append((decision, options))
    if not studied:
        raise ValueError("No hay tiradas tuyas con más de una forma de jugarlas")

    jobs = []
    for decision, options in studied:
        first = seed + decision.number * SEED_STRIDE
        jobs.extend(((decision.number, i), c.line.end, data["yo"], first) for i, c in enumerate(options))
    wins, cut = simulate(jobs, simulations, model_path, processes)

    result = {
        "partida": data["id"],
        "simulaciones": simulations,
        "cortadas": cut,
        "tiradas": [report(decision, options, wins) for decision, options in studied],
    }
    archivo.write(archivo.analysis_path(path), result)
    return result