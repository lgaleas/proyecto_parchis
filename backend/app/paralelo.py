# backend/app/paralelo.py
"""
Un único sitio que decide cuántos procesos usa TODO el sistema
(entrenamiento, evaluación, estadísticas, informes lentos, calibración y el
consejo de la web), y el patrón común para repartir trabajo entre procesos
con la red cargada en cada hijo.

Cuántos procesos (processes()), por orden:
1. Lo elegido en la web (pestaña Sistema, ajustes/sistema.json), si cabe en
   los hilos que ve el contenedor.
2. PARCHIS_PROCESOS (docker-compose.yml / .env): se usa tal cual.
3. La medida del barrido de rendimiento guardada (ajustes/paralelo.json), si
   se midió con los MISMOS hilos que ve ahora el contenedor (si Docker cambia
   la afinidad o la cuota, la medida ya no vale).
4. Si no, todos los hilos lógicos que ve el contenedor (afinidad y cuota del
   cgroup, ver training/sistema.py): nunca se suponen 16 si Docker da menos.

Por qué los hilos lógicos y no los núcleos físicos por defecto: el autojuego
y la búsqueda son Python puro (intérprete, diccionarios, dataclasses), con
muchos saltos y fallos de caché, justo el caso en que SMT aporta algo. El
barrido decide y lo deja escrito.

Convivencia:
- El entrenamiento baja su prioridad (TRAINING_NICE) y la de su autogrupo:
  los kernels con autogroup reparten la CPU por SESIÓN, y el nice de un
  proceso solo cuenta frente a los de su sesión. El entrenamiento corre en
  su propia sesión (start_new_session), así que se baja la del grupo.
- Lo de fondo (medir estadísticas, gemas, comparar, simulaciones) usa
  BACKGROUND_NICE y la mitad de procesos mientras se entrena.
- El consejo de la web usa todos los procesos y prioridad normal: hay una
  persona esperando.

Pool con red (pool_map): cada hijo carga sus redes UNA vez (initializer),
torch con un solo hilo (16 procesos × N hilos de torch se pisarían) y se
muere solo si muere su padre. La función que se reparte vive en su módulo
(se pasa por nombre) y usa child_agent(). Con un solo proceso o un solo
elemento todo corre en este proceso, con el mismo código.
"""

import json
import os
import signal
import threading
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from multiprocessing import get_context
from typing import Any, Callable, Dict, Iterable, Iterator, List, Optional, Sequence, Tuple

from . import ajustes

ENV_PROCESSES = "PARCHIS_PROCESOS"
SWEEP_PATH = os.environ.get("PARCHIS_PARALELO", os.path.join("ajustes", "paralelo.json"))
CHOSEN, FORCED, MEASURED, THREADS = "elegido", "forzado", "medido", "hilos"  # de dónde sale el número (source())
TRAINING_NICE = 10
BACKGROUND_NICE = 5
DEFAULT_SMT_SHARE = 0.3        # lo que aporta un hilo SMT de más frente a un núcleo, hasta medirlo
TRAINING_CHECK_SECONDS = 5.0   # cada cuánto se vuelve a mirar si hay un entrenamiento en marcha
PARENT_CHECK_SECONDS = 1.0
AUTOGROUP = "/proc/self/autogroup"


# --- Lo que hay y lo que se usa ---

def available_threads() -> int:
    """Hilos lógicos que el contenedor deja usar (afinidad y cuota del cgroup)."""
    from .training.sistema import logical_cores
    return logical_cores()


def _physical() -> int:
    from .training.sistema import physical_cores
    return physical_cores()


def _chosen() -> Optional[int]:
    """Lo elegido en la web, si todavía cabe en los hilos que ve el contenedor."""
    value = ajustes.load().processes
    return value if value is not None and value <= available_threads() else None


def _forced() -> Optional[int]:
    text = os.environ.get(ENV_PROCESSES, "").strip()
    if not text:
        return None
    try:
        value = int(text)
    except ValueError:
        return None
    return value if value >= 1 else None


def measured() -> Optional[dict]:
    """La medida del barrido, si existe y se tomó con los mismos hilos que hay ahora."""
    try:
        with open(SWEEP_PATH, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or not isinstance(data.get("procesos"), int):
        return None
    if data.get("hilos") != available_threads() or not 1 <= data["procesos"] <= data["hilos"]:
        return None
    return data


def processes() -> int:
    """Procesos para todo el sistema (ver el docstring del módulo)."""
    chosen = _chosen()
    if chosen is not None:
        return chosen
    forced = _forced()
    if forced is not None:
        return forced
    sweep = measured()
    return sweep["procesos"] if sweep else available_threads()


def source() -> str:
    """De dónde sale processes(): CHOSEN, FORCED, MEASURED o THREADS."""
    if _chosen() is not None:
        return CHOSEN
    if _forced() is not None:
        return FORCED
    return MEASURED if measured() else THREADS


def save_measure(chosen: int, rates: Dict[int, float]) -> str:
    """Guarda el resultado del barrido: desde ahora es el número por defecto."""
    from . import archivo
    from .horas import now

    archivo.write(SWEEP_PATH, {
        "procesos": chosen,
        "hilos": available_threads(),
        "fisicos": _physical(),
        "ritmos": {str(n): round(rate, 4) for n, rate in sorted(rates.items())},
        "fecha": now(),
    })
    return SWEEP_PATH


def smt_share() -> float:
    """
    Lo que rinde cada hilo SMT de más frente a un núcleo físico (0..1), sacado
    del barrido si midió con los núcleos físicos y con todos los hilos.
    """
    sweep = measured()
    if sweep:
        rates = {int(n): rate for n, rate in sweep.get("ritmos", {}).items()}
        physical, logical = sweep.get("fisicos"), sweep.get("hilos")
        if physical and logical and logical > physical and rates.get(physical) and logical in rates:
            gain = rates[logical] / rates[physical] - 1
            return max(0.0, min(1.0, gain * physical / (logical - physical)))
    return DEFAULT_SMT_SHARE


def capacity(count: int) -> float:
    """
    Núcleos físicos "equivalentes" con `count` procesos: hasta los núcleos
    físicos cuenta cada proceso entero, los hilos SMT de más suman smt_share()
    y más allá de los hilos lógicos no se suma nada. Sirve para comparar
    ritmos entre corridas con distintos procesos.
    """
    physical, logical = _physical(), available_threads()
    return min(count, physical) + smt_share() * max(0, min(count, logical) - physical)


# --- Convivencia ---

_training: Tuple[float, bool] = (-TRAINING_CHECK_SECONDS, False)


def invalidate_training_cache() -> None:
    """Obliga a la próxima consulta de training_running() a comprobar el estado real."""
    global _training
    _training = (-TRAINING_CHECK_SECONDS, False)


def training_running() -> bool:
    """¿Hay un entrenamiento en marcha? (se recuerda unos segundos: se pregunta a menudo)."""
    global _training
    now = time.monotonic()
    if now - _training[0] < TRAINING_CHECK_SECONDS:
        return _training[1]
    try:
        from .training.estado import training_running as running
        value = running()
    except Exception:  # el estado del entrenamiento nunca debe romper otra cosa
        value = False
    _training = (now, value)
    return value


def background_processes() -> int:
    """Procesos para lo de fondo: la mitad mientras se entrena, para no ahogar al entrenamiento ni a la web."""
    count = processes()
    return max(1, count // 2) if training_running() else count


def lower_priority(nice: int, group: bool = False) -> int:
    """
    Baja la prioridad de este proceso hasta `nice` (nunca la sube; los hijos
    lo heredan). group=True baja también la de su autogrupo: úsalo solo en un
    proceso con sesión propia (el entrenamiento), porque afecta a toda la sesión.
    Devuelve el nice final.
    """
    try:
        current = os.nice(0)
        if current < nice:
            os.nice(nice - current)
    except OSError:
        pass
    if group and nice > 0:
        try:
            with open(AUTOGROUP, "w", encoding="utf-8") as f:
                f.write(str(nice))
        except OSError:
            pass
    return os.nice(0)


def _watch_parent(parent: int) -> None:
    """Si el padre muere (p. ej. un SIGKILL en una recarga), el hijo se va con él: nada de huérfanos."""
    def watch() -> None:
        while True:
            time.sleep(PARENT_CHECK_SECONDS)
            if os.getppid() != parent:
                os._exit(0)

    threading.Thread(target=watch, name="vigila-padre", daemon=True).start()


def init_child(nice: int = 0) -> None:
    """Lo que hace todo proceso hijo al arrancar: torch a un hilo, Ctrl+C al padre, prioridad y vigía."""
    import torch

    torch.set_num_threads(1)
    try:
        torch.set_num_interop_threads(1)
    except RuntimeError:  # solo se puede fijar antes de usarlo; si ya se usó, da igual
        pass
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    lower_priority(nice)
    _watch_parent(os.getppid())


# --- Pool con la red cargada en cada hijo ---

_agents: List[Any] = []


def _load(models: Sequence[str], depth: int) -> None:
    global _agents
    if not models:
        _agents = []
        return
    from .ai.agent import load_agent
    _agents = [load_agent(path, depth=depth) for path in models]


def _init_network(models: Sequence[str], depth: int, nice: int) -> None:
    init_child(nice)
    _load(models, depth)


def child_agent(index: int = 0):
    """El agente número `index` de este proceso (los modelos que se pasaron a pool_map, en orden)."""
    return _agents[index] if index < len(_agents) else None


def pool_map(
    function: Callable[[Any], Any],
    items: Iterable[Any],
    *,
    models: Sequence[str] = (),
    depth: int = 0,
    workers: Optional[int] = None,
    nice: int = BACKGROUND_NICE,
) -> Iterator[Tuple[Any, Any]]:
    """
    (elemento, function(elemento)) de cada elemento, según van terminando.
    `function` debe ser una función de módulo (se pasa por nombre) y usar
    child_agent(). `models`: rutas que carga cada hijo, a profundidad `depth`.
    Por defecto, background_processes() procesos con prioridad baja.
    """
    items = list(items)
    count = max(1, min(len(items), workers or background_processes()))
    if count == 1:
        _load(tuple(models), depth)
        for item in items:
            yield item, function(item)
        return
    with ProcessPoolExecutor(
        count,
        mp_context=get_context("spawn"),
        initializer=_init_network,
        initargs=(tuple(models), depth, nice),
    ) as pool:
        futures = {pool.submit(function, item): item for item in items}
        try:
            for future in as_completed(futures):
                yield futures[future], future.result()
        finally:
            for future in futures:
                future.cancel()