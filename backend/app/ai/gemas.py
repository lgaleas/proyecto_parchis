# backend/app/ai/gemas.py
"""
Cuánto vale guardar una gema: parada óptima con un número limitado de usos.
Las gemas no pasan a otras partidas: una gema sin usar al final no vale nada.

Con n tiradas por delante y k gemas:

    V(n, k) = V(n−1, k) + E[ max(0, G − (V(n−1, k) − V(n−1, k−1))) ]

G = lo que gana rotar una tirada cualquiera (media de las 36 − lo que vale
la que salió; 0 si no pierde). Se rota si G supera lo que vale guardar la
gema, V(n−1, k) − V(n−1, k−1): alto al principio, 0 en las últimas tiradas.

La distribución de G y el avance por tirada salen de tus partidas
(POST /informes/gemas, ver estadisticas/gemas.py). Se supone como mucho una
rotada por tirada; las segundas rotadas en la misma tirada las resuelve
dice_guide.
"""

import json
import math
import os
from dataclasses import dataclass
from typing import List, Optional, Tuple

from ..engine.constants import PLAYERS
from ..engine.state import GameState
from .features import MAX_PROGRESS, progress

GEMS_PATH = os.environ.get("PARCHIS_GEMAS", "models/gemas.json")
Gains = Tuple[Tuple[float, float], ...]  # (ganancia de rotar, probabilidad), solo ganancias > 0


def gem_values(gains: Gains, rolls: int, gems: int) -> List[float]:
    """V(rolls, k) para k = 0..gems: lo que esperas ganar con k gemas y `rolls` tiradas por delante."""
    row = [0.0] * (gems + 1)
    for _ in range(rolls):
        row = [0.0] + [
            row[k] + sum(p * max(0.0, g - (row[k] - row[k - 1])) for g, p in gains)
            for k in range(1, gems + 1)
        ]
    return row


@dataclass(frozen=True)
class GemCalibration:
    pips_per_roll: float  # avance neto medio por tirada (con capturas y bonos)
    gains: Gains

    def rolls_left(self, game: GameState) -> int:
        """Tiradas que le quedan a la partida: las del jugador más cerca de ganar."""
        return min(math.ceil((MAX_PROGRESS - progress(game, p)) / self.pips_per_roll) for p in PLAYERS)

    def costs(self, game: GameState, player: str, left: int) -> Tuple[float, ...]:
        """costs[k − 1] = lo que vale guardar la gema si te quedan k (contando tras esta tirada)."""
        values = gem_values(self.gains, max(0, self.rolls_left(game) - 1), left)
        return tuple(values[k] - values[k - 1] for k in range(1, left + 1))


def save(calibration: GemCalibration, path: str = GEMS_PATH) -> str:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"avancePorTirada": calibration.pips_per_roll,
                   "ganancias": [list(item) for item in calibration.gains]}, f, indent=1)
    return path


def load(path: str = GEMS_PATH) -> Optional[GemCalibration]:
    """None si aún no se calibró."""
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    return GemCalibration(data["avancePorTirada"], tuple((g, p) for g, p in data["ganancias"]))