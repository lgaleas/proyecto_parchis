# backend/app/ai/cache_rasgos.py
"""
Caché de RASGOS de posiciones (features.encode_all, lo más caro de valorar).
No depende de los pesos de la red: es única por proceso, compartida por todos
los agentes, y sobrevive a cada tarea de autojuego y a Agent.clear_cache.

Tamaño: PARCHIS_CACHE_RASGOS posiciones (≈ 1,5 kB cada una).
"""

import os
import threading
from typing import Dict, Hashable

import numpy as np

from ..engine.constants import PLAYERS
from ..engine.engine import TurnState
from .features import encode_all

ENCODING_CACHE_SIZE = int(os.environ.get("PARCHIS_CACHE_RASGOS", "50000"))

__all__ = ["ENCODINGS", "ENCODING_CACHE_SIZE", "EncodingCache", "configure_encoding_cache"]


class EncodingCache:
    """
    position_key -> matriz (jugadores × rasgos) en float32. LRU: un acierto
    pasa al final; al llenarse sale la más antigua. Se codifica FUERA del lock
    (es lo caro): si dos hilos codifican la misma posición a la vez, gana cualquiera.
    """

    def __init__(self, size: int):
        self._items: Dict[Hashable, np.ndarray] = {}
        self._size = max(0, size)
        self._lock = threading.Lock()

    def configure(self, size: int) -> None:
        with self._lock:
            self._size = max(0, size)
            self._items.clear()

    def get(self, key: Hashable, turn: TurnState) -> np.ndarray:
        with self._lock:
            found = self._items.pop(key, None)
            if found is not None:
                self._items[key] = found
                return found
        encoded = encode_all(turn)
        row = np.asarray([encoded[player] for player in PLAYERS], dtype=np.float32)
        if self._size:
            with self._lock:
                while len(self._items) >= self._size:
                    self._items.pop(next(iter(self._items)))
                self._items[key] = row
        return row


ENCODINGS = EncodingCache(ENCODING_CACHE_SIZE)


def configure_encoding_cache(size: int) -> None:
    """Cambia el tamaño de la caché de rasgos y la vacía (0 = sin caché)."""
    ENCODINGS.configure(size)