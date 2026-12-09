# backend/app/api/medidas.py
"""
Caché de partidas por ruta, rápidas (solo motor) o medidas con la red. Las
medidas se guardan en disco (informes/medidas.pkl) y sobreviven a los
reinicios. Una medida caduca si cambia el archivo de la partida o el del
modelo (el sello del modelo lo da quien crea la caché: `model_stamp`).

Concurrencia:
- Un candado POR PARTIDA: dos peticiones no miden dos veces la misma, pero
  medir una no bloquea la lectura ni la medición de otra.
- Un candado corto solo para tocar el diccionario.
- Leer lo que ya está (cached, fresh) nunca espera a ningún candado largo.
"""

import os
import pickle
import tempfile
import threading
from typing import Callable, Dict, Optional, Sequence, Tuple

from .. import paralelo
from ..ai.agent import DEFAULT_MODEL_PATH
from ..estadisticas.datos import Game, load_game
from ..estadisticas.medir import measured_game
from ..reportes import REPORTS_DIR

CACHE_FILE = os.path.join(REPORTS_DIR, "medidas.pkl")
CACHE_VERSION = 6   # súbelo si cambian Game o Roll, o las reglas del motor: las medidas guardadas se descartan
CACHE_ERRORS = (OSError, EOFError, pickle.PickleError, AttributeError, ImportError, TypeError, ValueError)
SAVE_EVERY = 8      # partidas medidas en paralelo entre guardados en disco

Stamp = Tuple[float, Optional[float]]  # (fecha del archivo de la partida, fecha del modelo con que se midió)
Items = Dict[str, Tuple[Stamp, Optional[Game]]]

_measuring = threading.Lock()  # una sola medición en paralelo a la vez


def _read(path: str) -> Items:
    try:
        with open(path, "rb") as f:
            data = pickle.load(f)
    except CACHE_ERRORS:
        return {}
    if not isinstance(data, dict) or data.get("version") != CACHE_VERSION:
        return {}
    return data.get("medidas", {})


def _write(path: str, items: Items) -> None:
    folder = os.path.dirname(path) or "."
    os.makedirs(folder, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=folder, suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as f:
            pickle.dump({"version": CACHE_VERSION, "medidas": items}, f)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise


class MeasureCache:
    def __init__(
        self,
        measured: bool,
        agent: Callable[[], object],
        model_stamp: Callable[[], Optional[float]],
        store: Optional[str] = None,
    ):
        self._measured = measured
        self._agent = agent
        self._model_stamp = model_stamp
        self._store = store
        self._items: Items = _read(store) if store else {}
        self._guard = threading.Lock()  # solo para tocar _items, _dirty y _locks (nunca se mide con él)
        self._locks: Dict[str, threading.Lock] = {}
        self._dirty = False

    def _stamp(self, path: str) -> Optional[Stamp]:
        try:
            mtime = os.path.getmtime(path)
        except OSError:
            return None
        return mtime, (self._model_stamp() if self._measured else None)

    def _lock_of(self, path: str) -> threading.Lock:
        with self._guard:
            return self._locks.setdefault(path, threading.Lock())

    def fresh(self, path: str) -> bool:
        """¿Está al día (o ya no existe el archivo)?"""
        stamp = self._stamp(path)
        cached = self._items.get(path)
        return stamp is None or (cached is not None and cached[0] == stamp)

    def cached(self, path: str) -> Optional[Game]:
        """La partida si ya está al día; None si no (sin calcular nada)."""
        cached = self._items.get(path)
        return cached[1] if cached is not None and cached[0] == self._stamp(path) else None

    def get(self, path: str) -> Optional[Game]:
        """La partida, midiéndola si hace falta; None si no se puede leer o rejugar."""
        stamp = self._stamp(path)
        if stamp is None:
            return None
        with self._lock_of(path):
            cached = self._items.get(path)
            if cached is None or cached[0] != stamp:
                try:
                    game = load_game(path, self._agent() if self._measured else None)
                except (ValueError, KeyError, OSError):
                    game = None
                cached = (stamp, game)
                with self._guard:
                    self._items[path] = cached
                    self._dirty = True
        return cached[1]

    def measure_all(self, paths: Sequence[str]) -> None:
        """
        Mide en paralelo las partidas que falten (paralelo.pool_map: procesos
        de fondo, cada uno con su propia red). Cada resultado entra en la caché
        al llegar (el progreso de la UI avanza) y se guarda en disco cada
        SAVE_EVERY partidas. Con una sola pendiente no se arrancan procesos.
        """
        with _measuring:
            stamps = {path: self._stamp(path) for path in paths}
            missing = [
                path for path, stamp in stamps.items()
                if stamp is not None and (path not in self._items or self._items[path][0] != stamp)
            ]
            if len(missing) <= 1:
                for path in missing:
                    self.get(path)
                return
            results = paralelo.pool_map(measured_game, missing, models=(DEFAULT_MODEL_PATH,))
            for done, (path, (game, _)) in enumerate(results, start=1):
                with self._guard:
                    self._items[path] = (stamps[path], game)
                    self._dirty = True
                if done % SAVE_EVERY == 0:
                    self.save()
            self.save()

    def save(self) -> None:
        """Guarda en disco lo nuevo y olvida las partidas cuyo archivo ya no existe."""
        if self._store is None:
            return
        with self._guard:
            for gone in [p for p in self._items if not os.path.exists(p)]:
                del self._items[gone]
                self._locks.pop(gone, None)
                self._dirty = True
            if self._dirty:
                _write(self._store, dict(self._items))
                self._dirty = False