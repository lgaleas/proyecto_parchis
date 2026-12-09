# backend/app/ajustes.py
"""
Ajustes del sistema que se cambian desde la web (ajustes/sistema.json):

- procesos: cuántos procesos usa TODO (entrenamiento, estadísticas, informes
  lentos y consejo de la web). None = automático (ver app/paralelo.py).
- respaldos: cuántos respaldos de models/respaldos/ se conservan.

Se recuerda por fecha del archivo: leerlo en cada consulta cuesta un stat.
"""

import os
import threading
from dataclasses import dataclass
from typing import Optional, Tuple

from . import archivo

PATH = os.environ.get("PARCHIS_SISTEMA", os.path.join("ajustes", "sistema.json"))
DEFAULT_BACKUPS = 3
MAX_BACKUPS = 50
MAX_PROCESSES = 1024


@dataclass(frozen=True)
class SystemSettings:
    processes: Optional[int] = None
    backups: int = DEFAULT_BACKUPS


_lock = threading.Lock()
_cache: Tuple[Optional[float], SystemSettings] = (None, SystemSettings())


def _between(value: object, low: int, high: int) -> Optional[int]:
    return value if type(value) is int and low <= value <= high else None


def load() -> SystemSettings:
    """Los ajustes guardados; los de por defecto si aún no hay o el archivo está roto."""
    global _cache
    try:
        mtime = os.path.getmtime(PATH)
    except OSError:
        return SystemSettings()
    with _lock:
        if _cache[0] == mtime:
            return _cache[1]
    try:
        data = archivo.load(PATH)
        settings = SystemSettings(
            processes=_between(data.get("procesos"), 1, MAX_PROCESSES),
            backups=_between(data.get("respaldos"), 1, MAX_BACKUPS) or DEFAULT_BACKUPS,
        )
    except (OSError, ValueError, AttributeError):
        settings = SystemSettings()
    with _lock:
        _cache = (mtime, settings)
    return settings


def save(settings: SystemSettings) -> str:
    global _cache
    archivo.write(PATH, {"procesos": settings.processes, "respaldos": settings.backups})
    with _lock:
        _cache = (os.path.getmtime(PATH), settings)
    return PATH