# backend/app/training/estado.py
"""
Estado del entrenamiento en curso (informes/entrenamiento/estado.json): lo
escribe train.py y lo lee la web. Además de las ventanas y evaluaciones,
lleva la fase, el progreso de la evaluación en curso, los ritmos y el
tiempo que falta (eta_segundos, eta_fin en hora de Ecuador).

Es el ÚNICO sitio que decide si hay un entrenamiento en marcha
(training_running): lo usan la API, paralelo.py y los informes lentos.
"""

import os
from typing import Any, Dict, Optional

from .. import archivo
from ..horas import now
from .metricas import MetricsLog

DEFAULT_FOLDER = os.path.join("informes", "entrenamiento")
STATE_FILE = "estado.json"
CONSOLE_FILE = "consola.log"
RUNNING_STATES = ("iniciando", "entrenando", "evaluando")


def state_path(folder: str) -> str:
    return os.path.join(folder, STATE_FILE)


def read_state(folder: str) -> Optional[dict]:
    try:
        return archivo.load(state_path(folder))
    except (OSError, ValueError):
        return None


def _zombie(pid: int) -> bool:
    """Un proceso muerto que nadie recogió: os.kill(pid, 0) aún dice que existe."""
    try:
        with open(f"/proc/{pid}/stat", encoding="utf-8") as f:
            return f.read().rpartition(")")[2].split()[0] == "Z"
    except (OSError, IndexError):
        return False


def is_alive(pid: object) -> bool:
    """¿Existe y está vivo el proceso `pid`? (los zombis cuentan como muertos)."""
    if not isinstance(pid, int) or pid <= 0:  # os.kill(-1, 0) señalaría a TODOS los procesos
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return not _zombie(pid)


def training_running(folder: str = DEFAULT_FOLDER) -> bool:
    """¿Hay un entrenamiento en marcha según su estado y con su proceso vivo?"""
    state = read_state(folder)
    return bool(state) and state.get("estado") in RUNNING_STATES and is_alive(state.get("pid"))


class TrainingState:
    def __init__(self, folder: str, log: MetricsLog, args: Dict[str, Any]):
        self._path = state_path(folder)
        self._log = log
        self._fields: Dict[str, Any] = {
            "estado": "iniciando",
            "fase": None,                       # autojuego · evaluacion · prueba_final · publicando
            "mensaje": "",
            "pid": os.getpid(),
            "inicio": now(),
            "args": args,
            "partidas": 0,
            "total": args["partidas"],
            "lr": None,
            "epsilon": None,
            "campeones": 0,
            "sin_mejora": 0,
            "minutos": 0.0,
            "partidas_por_s": None,             # media de toda la corrida (con evaluaciones)
            "ritmo_autojuego": None,            # partidas/s de autojuego recientes
            "ritmo_por_proceso": None,          # el anterior / procesos útiles (sirve para estimar otras corridas)
            "segundos_autojuego": 0.0,
            "segundos_evaluacion": 0.0,
            "ultima_evaluacion_segundos": None,
            "evaluaciones_hechas": 0,
            "evaluaciones_total": None,         # incluye la prueba final
            "eval_hechos": None,                # pares jugados en la evaluación en curso
            "eval_total": None,
            "eval_etiqueta": None,
            "eta_segundos": None,
            "eta_fin": None,
        }

    def update(self, **fields: Any) -> None:
        self._fields.update(fields)
        self._fields["actualizado"] = now()
        archivo.write(
            self._path,
            {**self._fields, "ventanas": self._log.windows, "evaluaciones": self._log.evaluations},
        )