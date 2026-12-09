# backend/app/estadisticas/gemas.py
"""
Calibra el precio de las gemas con tus partidas (lo usa la guía de dados).
Se lanza desde la web: POST /informes/gemas (estado y resultado en GET).

En cada tirada registrada (tuya o del rival, desde quien tira) mide cuánto
ganaría rotando cada una de las 36 tiradas, y el avance neto por tirada de
quien gana. Cada partida se mide en un proceso (paralelo.pool_map) y se
juntan en el orden de las partidas. Guarda models/gemas.json; el consejo de
la web usa el precio nuevo sin reiniciar (api/trabajos.py vacía su caché).
"""

import os
from collections import Counter
from typing import Optional, Sequence, Tuple

from .. import archivo, paralelo
from ..ai.agent import roll_average
from ..ai.features import DICE_OUTCOMES, MAX_PROGRESS
from ..ai.gemas import GemCalibration, gem_values, save
from ..replay import walk
from ..reportes import require_agent

EXAMPLE_ROLLS = (40, 20, 10, 5, 2)

Measure = Tuple[Counter, int, Optional[float], str]  # (ganancias, posiciones, avance por tirada, problema)


def measure_game(path: str) -> Measure:
    """Lo que aporta UNA partida a la calibración (con la red del proceso)."""
    agent = paralelo.child_agent()
    data = archivo.load(path)
    try:
        rolls = [s for s in walk(data) if s.entry["tipo"] == "tirada"]
    except (ValueError, KeyError) as exc:
        return Counter(), 0, None, str(exc)
    bins: Counter = Counter()
    for step in rolls:
        game = step.before.game
        values = agent.dice_values(game, game.current_player)
        mean = roll_average(values)
        for d1, d2, weight in DICE_OUTCOMES:
            gain = round(mean - values[(d1, d2)], 3)  # de décima en décima de punto
            if gain > 0:
                bins[gain] += weight / 36
    winner_rolls = sum(s.entry["jugador"] == data["ganador"] for s in rolls)
    pips = MAX_PROGRESS / winner_rolls if winner_rolls else None
    return bins, len(rolls), pips, ""


def calibrate_gems(paths: Sequence[str], model_path: str, processes: Optional[int] = None) -> dict:
    """Calibra, guarda models/gemas.json y devuelve el resumen para la UI."""
    require_agent(model_path, depth=0)  # que el modelo carga antes de arrancar procesos
    results = dict(paralelo.pool_map(measure_game, paths, models=(model_path,), workers=processes))

    bins: Counter = Counter()
    positions, pips, skipped = 0, [], []
    for path in paths:  # en el orden de siempre: el resultado no depende de qué proceso terminó antes
        found, count, pip, problem = results[path]
        if problem:
            skipped.append({"archivo": os.path.basename(path), "motivo": problem})
            continue
        for gain, weight in found.items():
            bins[gain] += weight
        positions += count
        if pip is not None:
            pips.append(pip)
    if not positions or not pips:
        raise ValueError("No hay partidas terminadas que medir")

    calibration = GemCalibration(
        pips_per_roll=sum(pips) / len(pips),
        gains=tuple(sorted((g, w / positions) for g, w in bins.items())),
    )
    save(calibration)
    examples = []
    for rolls in EXAMPLE_ROLLS:
        v = gem_values(calibration.gains, rolls, 2)
        examples.append({"tiradasQueQuedan": rolls, "umbralUnaGema": v[1], "umbralDosGemas": v[2] - v[1]})
    return {
        "posiciones": positions,
        "partidas": len(paths) - len(skipped),
        "saltadas": skipped,
        "avancePorTirada": calibration.pips_per_roll,
        "ejemplos": examples,
    }