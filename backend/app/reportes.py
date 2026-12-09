# backend/app/reportes.py
"""
Piezas comunes de los informes. Todos se entregan a la web (api/informes.py
para los rápidos, api/trabajos.py para los lentos que simulan partidas).
Probabilidades, suertes, ventajas y errores van siempre como fracción.
"""

import math
from typing import Callable, List, Sequence, Tuple

from . import archivo
from .ai.agent import Agent, load_agent

REPORTS_DIR = "informes"
Z95 = 1.96
LANE_GROUPS: Tuple[Tuple[str, Callable[[int], bool]], ...] = (
    ("0", lambda k: k == 0),
    ("1", lambda k: k == 1),
    ("2 o más", lambda k: k >= 2),
)


def proportion_margin(p: float, n: int) -> float:
    """Margen al 95% de una proporción (aproximación normal: para muestras grandes)."""
    return Z95 * math.sqrt(p * (1 - p) / n) if n else 0.0


def wilson(hits: int, n: int) -> Tuple[float, float]:
    """Intervalo al 95% de una proporción: no se sale de [0, 1] y vale con pocas partidas."""
    if not n:
        return 0.0, 1.0
    p, z2 = hits / n, Z95 ** 2
    center = (p + z2 / (2 * n)) / (1 + z2 / n)
    half = Z95 * math.sqrt(p * (1 - p) / n + z2 / (4 * n * n)) / (1 + z2 / n)
    return max(0.0, center - half), min(1.0, center + half)


def mean_margin(values: Sequence[float]) -> Tuple[float, float]:
    """Media y su margen al 95% (0, 0 si no hay valores)."""
    n = len(values)
    if n == 0:
        return 0.0, 0.0
    mean = sum(values) / n
    if n < 2:
        return mean, 0.0
    variance = sum((v - mean) ** 2 for v in values) / (n - 1)
    return mean, Z95 * math.sqrt(variance / n)


def game_paths(paths: Sequence[str], include_open: bool = False) -> List[str]:
    """Las partidas indicadas o, si no hay ninguna, las ganadas y perdidas (y las incompletas si se pide)."""
    if paths:
        return [p for p in paths if archivo.is_game_file(p)]
    statuses = archivo.STATUSES if include_open else (archivo.WON, archivo.LOST)
    return archivo.game_files(statuses)


def require_agent(path: str, depth: int) -> Agent:
    agent = load_agent(path, depth=depth)
    if agent is None:
        raise ValueError(f"No se pudo cargar el modelo {path}")
    return agent