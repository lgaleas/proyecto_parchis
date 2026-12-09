# backend/app/ai/evaluator.py
import threading
from typing import Dict, Hashable, List, Optional, Sequence

import numpy as np
import torch

from ..engine.constants import PLAYERS
from ..engine.engine import TurnState
from .cache_rasgos import ENCODINGS
from .jugadas import position_key
from .model import ValueNet

VALUE_CACHE_SIZE = 400_000


class Cancelled(Exception):
    """La búsqueda se canceló: la partida cambió mientras se pensaba."""


class Evaluator:
    """Encapsula la red neuronal y la caché de valores (predicciones)."""

    def __init__(self, model: ValueNet):
        self.model = model
        self._cache: Dict[Hashable, float] = {}
        self._lock = threading.RLock()
        self._cancel: Optional[threading.Event] = None

    def set_cancel_token(self, token: Optional[threading.Event]) -> None:
        with self._lock:
            self._cancel = token

    def check_cancelled(self) -> None:
        if self._cancel is not None and self._cancel.is_set():
            raise Cancelled()

    def clear_cache(self) -> None:
        with self._lock:
            self._cache.clear()

    def win_probabilities(self, turns: Sequence[TurnState], perspective: str) -> List[float]:
        with self._lock:
            self.check_cancelled()
            probabilities = [0.0] * len(turns)
            missing: Dict[Hashable, List[int]] = {}
            sample: Dict[Hashable, TurnState] = {}

            for i, turn in enumerate(turns):
                game = turn.game
                if game.is_game_over:
                    probabilities[i] = float(game.winner == perspective)
                    continue

                key = position_key(turn)
                cached = self._cache.get((key, perspective))
                if cached is not None:
                    probabilities[i] = cached
                else:
                    missing.setdefault(key, []).append(i)
                    sample.setdefault(key, turn)

            if missing:
                keys = list(missing)
                rows = np.stack([ENCODINGS.get(key, sample[key]) for key in keys])
                batch = torch.from_numpy(rows.reshape(-1, rows.shape[-1])).to(self.model.device)

                with torch.no_grad():
                    values = self.model(batch).tolist()

                if len(self._cache) + len(PLAYERS) * len(keys) > VALUE_CACHE_SIZE:
                    self._cache.clear()

                for index, key in enumerate(keys):
                    for offset, player in enumerate(PLAYERS):
                        self._cache[(key, player)] = values[len(PLAYERS) * index + offset]

                for key in keys:
                    value = self._cache[(key, perspective)]
                    for i in missing[key]:
                        probabilities[i] = value

            return probabilities

    def features_of(self, turn: TurnState) -> Dict[str, np.ndarray]:
        row = ENCODINGS.get(position_key(turn), turn)
        return {player: row[i] for i, player in enumerate(PLAYERS)}