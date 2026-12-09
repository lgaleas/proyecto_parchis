# backend/app/estadisticas/medir.py
"""
Medir UNA partida con la red del proceso: lo que se reparte con
paralelo.pool_map en las estadísticas de la web. Vive aparte para que
los hijos lo importen por nombre sin cargar nada más.
"""

from typing import Optional, Tuple

from .. import paralelo
from .datos import Game, load_game


def measured_game(path: str) -> Tuple[Optional[Game], str]:
    """(partida medida, "") o (None, motivo) si no se puede leer o rejugar con el motor actual."""
    try:
        return load_game(path, paralelo.child_agent()), ""
    except (ValueError, KeyError, OSError) as exc:
        return None, str(exc)