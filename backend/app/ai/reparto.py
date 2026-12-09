# backend/app/ai/reparto.py
"""
Pool de búsqueda PERSISTENTE para el consejo de la web: la parte cara de la
búsqueda (Agent._shallow_dice_values: cada posición × 21 tiradas, jugadas
enteras con el motor y valoradas con la red) repartida entre procesos.

- Se arranca una vez (en segundo plano al arrancar el backend, main.py, o al
  primer uso) y cada hijo carga la red UNA vez. Cada hijo conserva sus
  cachés de rasgos y valores entre peticiones.
- Unidad de trabajo: (posición, tirada). Se reparten en trozos contiguos
  (CHUNKS_PER_WORKER por proceso, para equilibrar). Dentro de cada posición
  las tiradas van en ROLL_ORDER: las que sacan ficha juntas y el resto por
  suma, porque tiradas distintas acaban a menudo en el mismo final (nadie
  puede mover, o 1-4 y 2-3 sobre la misma ficha). Así esos finales caen en
  el mismo trozo y la caché de rasgos de ese hijo los aprovecha. El
  resultado no cambia: cada unidad vuelve a su (posición, tirada).
- keep=True: cada hijo devuelve además la lista corta de cada unidad (las
  respuestas que la profundidad 2 sigue, Agent.shortlist). Los valores de
  ambos jugadores ya están en su caché: no cuesta nada extra y el proceso
  principal no tiene que volver a codificar ni a valorar.
- Gemas: los hijos no las ven. Las gemas y su precio se aplican en el
  proceso principal (rotadas.expected_roll), igual que en serie.
- Cancelación: el padre espera a los trozos mirando el token cada
  POLL_SECONDS. Si se activa, sube la GENERACIÓN (un entero en memoria
  compartida), cancela lo que no empezó y lanza Cancelled al momento. Los
  trozos en curso miran la generación antes de cada unidad y abandonan.
- Si un hijo muere o el pool se cerró por debajo (recarga, modelo nuevo),
  shallow devuelve None y el agente calcula en serie.
- Cierre: close() sube la generación, apaga el executor y espera (o termina)
  a cada hijo. main.py lo llama al apagar. Cada hijo se muere solo si muere
  su padre (paralelo.init_child) y docker-compose usa init: true.
- Modelo nuevo («Aplicar» en la web): shared_pool() mira la fecha del modelo
  en cada uso y, si cambió, cierra el pool y arranca otro.
"""

import atexit
import os
import threading
import time
import warnings
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from concurrent.futures.process import BrokenProcessPool
from multiprocessing import get_context
from typing import List, Optional, Sequence, Tuple

from .. import paralelo
from ..engine.engine import FIVE, roll_dice
from ..engine.state import GameState
from .agent import Agent, Cancelled, Replies, Searched, Tables, load_agent, roll_ends
from .features import DICE_OUTCOMES

# Trozos por proceso (16 procesos): 3 trozos → 1,21× el ideal; 12 → 1,05×.
CHUNKS_PER_WORKER = 12
POLL_SECONDS = 0.01    # cada cuánto mira el padre si hay que cancelar
WARM_SECONDS = 0.2     # cada tarea de calentamiento espera esto: así cada hijo recibe una
CLOSE_SECONDS = 2.0
MIN_WORKERS = 2        # con un solo proceso no hay pool: el agente calcula en serie

# Las tiradas que sacan ficha juntas y el resto por suma: los finales repetidos caen en el mismo trozo
ROLL_ORDER = tuple(sorted(
    DICE_OUTCOMES,
    key=lambda o: (FIVE in (o[0], o[1]) or o[0] + o[1] == FIVE, o[0] == o[1], o[0] + o[1], o[0]),
))

Unit = Tuple[int, GameState, int, int]  # (índice de la posición, posición, dado 1, dado 2)

# --- Lo que corre en cada hijo ---

_agent: Optional[Agent] = None
_generation = None


def _init(model_path: str, generation) -> None:
    global _agent, _generation
    paralelo.init_child()
    _agent = load_agent(model_path, depth=0)
    _generation = generation


def _ready(_: int) -> Tuple[int, bool]:
    time.sleep(WARM_SECONDS)
    return os.getpid(), _agent is not None


def _roll_values(task) -> Optional[List[Tuple[float, str, Optional[Tuple[GameState, ...]]]]]:
    """(valor, quién la juega, lista corta o None) de cada unidad; None si la generación cambió (cancelado)."""
    generation, perspective, units, keep = task
    if _agent is None:
        raise RuntimeError("El proceso de búsqueda no pudo cargar el modelo")
    out = []
    for game, d1, d2 in units:
        if _generation.value != generation:
            return None
        rolled = roll_dice(game, d1, d2)
        chooser = rolled.game.current_player
        ends = roll_ends(rolled)
        found = _agent.win_probabilities(ends, perspective)
        value = max(found) if chooser == perspective else min(found)
        short = tuple(t.game for t in _agent.shortlist(ends, chooser)) if keep else None
        out.append((value, chooser, short))
    return out


# --- Lo que corre en el backend ---

def _stamp(path: str) -> Optional[float]:
    try:
        return os.path.getmtime(path)
    except OSError:
        return None


def _split(units: Sequence[Unit], parts: int) -> List[Sequence[Unit]]:
    parts = max(1, min(parts, len(units)))
    size, extra = divmod(len(units), parts)
    chunks, start = [], 0
    for i in range(parts):
        end = start + size + (i < extra)
        chunks.append(units[start:end])
        start = end
    return chunks


class SearchPool:
    """Procesos con la red cargada, listos para repartir (posición, tirada)."""

    def __init__(self, model_path: str, workers: int):
        context = get_context("spawn")
        self.model_path = model_path
        self.workers = workers
        self.stamp = _stamp(model_path)
        self.broken = False
        self._generation = context.Value("q", 0)
        self._lock = threading.Lock()
        self._executor = ProcessPoolExecutor(
            workers, mp_context=context, initializer=_init, initargs=(model_path, self._generation),
        )

    def warm(self) -> int:
        """Arranca todos los hijos y espera a que carguen la red; devuelve cuántos la cargaron."""
        try:
            ready = list(self._executor.map(_ready, range(self.workers)))
        except (RuntimeError, BrokenProcessPool):
            self.broken = True
            return 0
        return sum(ok for _, ok in ready)

    def _discard(self, futures) -> None:
        with self._generation.get_lock():
            self._generation.value += 1
        for future in futures:
            future.cancel()

    def shallow(
        self, games: Sequence[GameState], perspective: str,
        cancel: Optional[threading.Event] = None, keep: bool = False,
    ) -> Optional[Searched]:
        """Lo mismo que Agent._shallow_dice_values, repartido. None = no se pudo (calcula en serie)."""
        units: List[Unit] = [
            (index, game, d1, d2) for index, game in enumerate(games) for d1, d2, _ in ROLL_ORDER
        ]
        with self._lock:
            if self.broken:
                return None
            generation = self._generation.value
            jobs = []
            try:
                for chunk in _split(units, self.workers * CHUNKS_PER_WORKER):
                    task = (generation, perspective, [(game, d1, d2) for _, game, d1, d2 in chunk], keep)
                    jobs.append((self._executor.submit(_roll_values, task), chunk))
            except (RuntimeError, BrokenProcessPool):
                self._discard([future for future, _ in jobs])
                self.broken = True
                return None

            pending = {future for future, _ in jobs}
            while pending:
                if cancel is not None and cancel.is_set():
                    self._discard(pending)
                    raise Cancelled()
                _, pending = wait(pending, timeout=POLL_SECONDS, return_when=FIRST_COMPLETED)
            if cancel is not None and cancel.is_set():
                raise Cancelled()

            tables: Tables = [{} for _ in games]
            replies: List[Optional[Replies]] = [{} if keep else None for _ in games]
            try:
                for future, chunk in jobs:
                    found = future.result()
                    if found is None:
                        raise Cancelled()
                    for (index, _, d1, d2), (value, chooser, short) in zip(chunk, found):
                        tables[index][(d1, d2)] = value
                        if keep:
                            replies[index][(d1, d2)] = (chooser, short)
            except Cancelled:
                raise
            except Exception as exc:  # hijo muerto, pool cerrado por debajo...: se calcula en serie
                warnings.warn(f"Pool de búsqueda descartado ({type(exc).__name__}: {exc}): se calcula en serie")
                self.broken = True
                return None
            return tables, replies

    def close(self) -> None:
        """Corta lo que esté en curso y apaga los hijos (sin dejar zombis)."""
        with self._generation.get_lock():
            self._generation.value += 1
        processes = list((getattr(self._executor, "_processes", None) or {}).values())
        self._executor.shutdown(wait=False, cancel_futures=True)
        for process in processes:
            process.join(timeout=CLOSE_SECONDS)
            if process.is_alive():
                process.terminate()
                process.join(timeout=CLOSE_SECONDS)


# --- El pool de la web (uno por proceso del backend) ---

_shared: Optional[SearchPool] = None
_shared_lock = threading.Lock()


def shared_pool(model_path: str) -> Optional[SearchPool]:
    """
    El pool del backend: se crea al primer uso y se rehace si se rompió,
    cambió el modelo o cambió el número de procesos (paralelo.processes()).
    None si no hay modelo o solo hay un proceso.
    """
    global _shared
    workers = paralelo.processes()
    stamp = _stamp(model_path)
    with _shared_lock:
        current = _shared
        stale = current is not None and (
            current.broken or current.stamp != stamp or current.model_path != model_path or current.workers != workers
        )
        if stale:
            _shared = None
            current.close()
            current = None
        if current is None and workers >= MIN_WORKERS and stamp is not None:
            current = _shared = SearchPool(model_path, workers)
        return current


class WebPool:
    """Lo que guarda el agente de la web: siempre usa el pool vigente del backend."""

    def __init__(self, model_path: str):
        self.model_path = model_path

    def shallow(
        self, games: Sequence[GameState], perspective: str,
        cancel: Optional[threading.Event] = None, keep: bool = False,
    ) -> Optional[Searched]:
        pool = shared_pool(self.model_path)
        return None if pool is None else pool.shallow(games, perspective, cancel, keep)

    def warm(self) -> int:
        pool = shared_pool(self.model_path)
        return 0 if pool is None else pool.warm()


def close_shared() -> None:
    global _shared
    with _shared_lock:
        pool, _shared = _shared, None
    if pool is not None:
        pool.close()


atexit.register(close_shared)