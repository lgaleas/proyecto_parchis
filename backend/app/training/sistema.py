# backend/app/training/sistema.py
"""
Lo que ofrece la máquina: núcleos, hilos, memoria y GPU.

Cuántos procesos usar NO se decide aquí sino en app/paralelo.py (un único
sitio para todo el sistema). Aquí solo se cuenta lo que hay:
- hilos lógicos que de verdad puede usar el contenedor: la afinidad
  (sched_getaffinity) y, si Docker limita la CPU (--cpus), la cuota del
  cgroup (cpu.max). Nunca se suponen 16 si el contenedor ve menos;
- núcleos físicos (sin SMT), según /proc/cpuinfo.

Medido (Ryzen 7 9700X, 8 núcleos / 16 hilos, rasgos v6, models/parchis.pt,
barrido de POST /informes/rendimiento, 8 partidas por proceso

    procesos   partidas/s   por proceso
        4         3,73         0,93
        8         7,22         0,90
       12         7,84         0,65
       16         9,21         0,58

Con los rasgos v3, 15 procesos ≈ 8. Con los v6 SMT sí suma: 16 procesos
rinden un 28 % más que 8 (cada hilo SMT de más aporta ≈ 0,28 de un núcleo,
paralelo.smt_share). Por eso el valor por defecto es 16, guardado en
ajustes/paralelo.json. Si cambia el motor o los rasgos, repite el barrido.
"""

import math
import os
from functools import lru_cache
from typing import Optional, Tuple

CGROUP_CPU_MAX = "/sys/fs/cgroup/cpu.max"


def _cgroup_quota() -> Optional[int]:
    """CPUs que permite la cuota del cgroup (redondeando hacia arriba); None sin límite."""
    try:
        with open(CGROUP_CPU_MAX, encoding="utf-8") as f:
            quota, period = f.read().split()[:2]
    except (OSError, ValueError):
        return None
    if quota == "max":
        return None
    try:
        return max(1, math.ceil(int(quota) / int(period)))
    except (ValueError, ZeroDivisionError):
        return None


@lru_cache(maxsize=1)
def logical_cores() -> int:
    """Hilos lógicos que este proceso puede usar (afinidad del contenedor y cuota del cgroup)."""
    if hasattr(os, "sched_getaffinity"):
        count = len(os.sched_getaffinity(0))
    else:
        count = os.cpu_count() or 1
    quota = _cgroup_quota()
    return max(1, min(count, quota) if quota else count)


@lru_cache(maxsize=1)
def physical_cores() -> int:
    """Núcleos físicos (sin hyperthreading) según /proc/cpuinfo; si no se puede leer, los lógicos."""
    try:
        with open("/proc/cpuinfo", encoding="utf-8") as f:
            lines = f.read().splitlines()
    except OSError:
        return logical_cores()
    cores = set()
    physical: Optional[str] = None
    core: Optional[str] = None
    for line in lines + [""]:
        key, _, value = line.partition(":")
        key = key.strip()
        if key == "physical id":
            physical = value.strip()
        elif key == "core id":
            core = value.strip()
        elif not line.strip():
            if core is not None:
                cores.add((physical, core))
            physical = core = None
    return max(1, min(len(cores) or logical_cores(), logical_cores()))


def memory_gb() -> Tuple[Optional[float], Optional[float]]:
    """(memoria total, memoria disponible) en GB; None si no se puede leer."""
    values = {}
    try:
        with open("/proc/meminfo", encoding="utf-8") as f:
            for line in f:
                key, _, rest = line.partition(":")
                values[key] = int(rest.split()[0]) / 1024 / 1024  # kB -> GB
    except (OSError, ValueError, IndexError):
        return None, None
    return values.get("MemTotal"), values.get("MemAvailable")


def describe() -> dict:
    """Lo que la web necesita para proponer procesos y dispositivo, y estimar la duración."""
    import torch

    from .. import paralelo

    total, available = memory_gb()
    return {
        "nucleosLogicos": logical_cores(),
        "nucleosFisicos": physical_cores(),
        "procesos": paralelo.processes(),
        "origenProcesos": paralelo.source(),       # elegido · forzado · medido · hilos
        "rendimientoSMT": paralelo.smt_share(),    # lo que aporta cada hilo SMT de más (0..1)
        "memoriaTotalGB": None if total is None else round(total, 1),
        "memoriaLibreGB": None if available is None else round(available, 1),
        "gpu": torch.cuda.is_available(),
    }