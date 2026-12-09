# backend/app/estadisticas/rival.py
"""
Cómo se compara el rival de UNA partida con todos tus rivales (cada uno es una
persona distinta). Lo usa api/informes_json.py en el detalle de la partida.

Nivel = error medio por decisión real (datos.Game.level(False)): lo que se
pierde frente a la mejor jugada según la red sin buscar. Con menos de
MIN_DECISIONS decisiones reales no se juzga (level es None).
"""

from typing import Optional, Sequence

from . import metricas as m

CATEGORIES = ("fuerte", "medio", "flojo")


def better_than(game, rivals: Sequence) -> Optional[float]:
    """Fracción de tus OTROS rivales que jugaron peor que este (None si no hay otros)."""
    others = [g.level(False) for g in rivals if g.source != game.source]
    if not others:
        return None
    level = game.level(False)
    return sum(other > level for other in others) / len(others)


def category(game, rivals: Sequence) -> Optional[str]:
    """Fuerte, medio o flojo según el tercio de tus rivales en el que cae."""
    if len(rivals) < len(CATEGORIES):
        return None
    for label, group in zip(CATEGORIES, m.terciles(rivals, lambda g: g.level(False))):
        if any(g.source == game.source for g in group):
            return label
    return None