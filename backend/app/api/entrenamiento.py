# backend/app/api/entrenamiento.py
"""
Entrenamiento desde la web. Las reglas de seguridad viven en app/modelos.py:
- se entrena sobre una copia en models/_trabajo/ (lo hace train.py);
- el destino nunca es el modelo en uso, ni respaldos/ ni _trabajo/;
- «Aplicar» es lo único que cambia models/parchis.pt: copia atómica y
  respaldo del anterior (salvo que sus pesos ya estén en otro archivo).

    GET    /entrenamiento            estado de la corrida (fase, progreso, tiempo restante, métricas, consola)
    GET    /entrenamiento/modelos    modelos de models/ (y las copias de trabajo de las corridas) con su tipo y si sirven
    DELETE /entrenamiento/modelos    borra un modelo (?ruta=...): nunca el que usa la web ni dados.pt
    GET    /entrenamiento/sistema    núcleos, memoria, GPU y los ajustes del sistema
    PUT    /entrenamiento/sistema    procesos para TODO el sistema (None = automático) y respaldos que se conservan
    POST   /entrenamiento            lanza una corrida
    POST   /entrenamiento/detener    detiene (termina la ronda o corta la evaluación) o fuerza
    POST   /entrenamiento/aplicar    pone un modelo en uso por la web
    DELETE /entrenamiento            borra la corrida que ya no corre (terminada, detenida, interrumpida o con error):
                                     su estado, gráficos, consola y copias de trabajo. Los modelos de
                                     candidatos/ y el de la web no se tocan.
"""

import os
import shutil
import signal
import subprocess
import sys
import threading
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from .. import ajustes, modelos, paralelo
from ..ai.agent import DEFAULT_MODEL_PATH
from ..horas import ZONE
from ..training import sistema
from ..training.estado import CONSOLE_FILE, DEFAULT_FOLDER, RUNNING_STATES, is_alive, read_state, state_path
from . import informes, routes
from .schemas import ApplyModelRequest, StopTrainingRequest, TrainingRequest

router = APIRouter(prefix="/entrenamiento", tags=["entrenamiento"])

REPORTS_FOLDER = DEFAULT_FOLDER
CONSOLE_LINES = 60
TAIL_BYTES = 16384
FLAGS = (
    ("partidas", "--partidas"),
    ("oculta", "--oculta"),
    ("lr", "--lr"),
    ("lrFinal", "--lr-final"),
    ("calentamiento", "--calentamiento"),
    ("lambdaTD", "--lambda"),
    ("perdida", "--perdida"),
    ("decaimiento", "--decaimiento"),
    ("recorteGrad", "--recorte-grad"),
    ("paciencia", "--paciencia"),
    ("epsilon", "--epsilon"),
    ("epsilonFinal", "--epsilon-final"),
    ("ventana", "--ventana-exploracion"),
    ("lote", "--lote"),
    ("informe", "--informe"),
    ("evaluarCada", "--evaluar-cada"),
    ("partidasEval", "--partidas-eval"),
    ("profundidad", "--profundidad"),
    ("procesos", "--procesos"),
    ("partidasPorTarea", "--partidas-por-tarea"),
    ("semilla", "--semilla"),
    ("dispositivo", "--dispositivo"),
)

_process: Optional[subprocess.Popen] = None
_lock = threading.Lock()


class SystemSettingsRequest(BaseModel):
    procesos: Optional[int] = Field(default=None, ge=1)  # None = automático (ver app/paralelo.py)
    respaldos: int = Field(default=ajustes.DEFAULT_BACKUPS, ge=1, le=ajustes.MAX_BACKUPS)


def _destination(name: str) -> str:
    path = os.path.normpath(name)
    problem = modelos.validate_destination(path)
    if problem:
        raise HTTPException(status_code=400, detail=problem)
    return path


def _model_path(name: str) -> str:
    """Un .pt que existe dentro de models/ (sin mirar si sirve) y no es el lector de dados."""
    path = os.path.normpath(name)
    if not path.endswith(modelos.MODEL_EXT) or not modelos.inside(path, modelos.MODELS_DIR):
        raise HTTPException(status_code=400, detail="El modelo debe ser un archivo .pt dentro de models/")
    if os.path.basename(path) == modelos.VISION_MODEL:
        raise HTTPException(status_code=400, detail="dados.pt es el lector de dados")
    if not os.path.exists(path):
        raise HTTPException(status_code=404, detail=f"No existe {path}")
    return path


def _existing_model(name: str) -> str:
    """Un modelo que existe dentro de models/ y que el código actual sabe cargar."""
    path = _model_path(name)
    info = modelos.inspect(path)
    if not info.compatible:
        raise HTTPException(status_code=400, detail=f"{path} no sirve: {info.reason}")
    return path


def _alive(pid: int) -> bool:
    if _process is not None and _process.pid == pid:
        return _process.poll() is None
    return is_alive(pid)


def _console_tail() -> list:
    try:
        with open(os.path.join(REPORTS_FOLDER, CONSOLE_FILE), "rb") as f:
            f.seek(0, os.SEEK_END)
            f.seek(max(0, f.tell() - TAIL_BYTES))
            text = f.read().decode("utf-8", errors="replace")
    except OSError:
        return []
    return text.splitlines()[-CONSOLE_LINES:]


def _status() -> dict:
    state = read_state(REPORTS_FOLDER)
    code = _process.poll() if _process is not None else None
    launching = _process is not None and code is None
    if state is None:
        estado, mensaje = ("iniciando", "") if launching else ("inactivo", "")
        if code not in (None, 0):
            estado, mensaje = "error", f"El proceso terminó con código {code}"
        return {
            "estado": estado,
            "mensaje": mensaje,
            "corriendo": launching,
            "ventanas": [],
            "evaluaciones": [],
            "consola": _console_tail(),
        }
    running = state["estado"] in RUNNING_STATES and _alive(state["pid"])
    if state["estado"] in RUNNING_STATES and not running:
        state = {
            **state,
            "estado": "interrumpido",
            "fase": None,
            "eta_segundos": None,
            "eta_fin": None,
            "mensaje": "El proceso de entrenamiento ya no existe",
        }
    return {**state, "corriendo": running, "consola": _console_tail()}


def is_training_active() -> bool:
    with _lock:
        return bool(_status()["corriendo"])


def _flags(body: TrainingRequest, source: Optional[str]) -> list:
    values = body.model_dump()
    flags = []
    for field, flag in FLAGS:
        if values[field] is not None:
            flags += [flag, str(values[field])]
    if source:
        flags += ["--desde", source]
    return flags


def _remove(path: str) -> None:
    try:
        os.remove(path)
    except OSError:
        pass


def _clear_folder(folder: str) -> None:
    """Vacía una carpeta (archivos y subcarpetas) sin borrar la carpeta misma."""
    if not os.path.isdir(folder):
        return
    for name in os.listdir(folder):
        path = os.path.join(folder, name)
        if os.path.isdir(path):
            shutil.rmtree(path, ignore_errors=True)
        else:
            _remove(path)


def _reap(proc: subprocess.Popen) -> None:
    try:
        proc.wait()
    except OSError:
        pass
    finally:
        paralelo.invalidate_training_cache()


def _spawn(body: TrainingRequest, destination: str, source: Optional[str]) -> None:
    global _process
    os.makedirs(REPORTS_FOLDER, exist_ok=True)
    _remove(state_path(REPORTS_FOLDER))
    argv = [
        sys.executable, "-u", "-m", "app.training.train",
        "--modelo", destination, "--informes", REPORTS_FOLDER, *_flags(body, source),
    ]
    with open(os.path.join(REPORTS_FOLDER, CONSOLE_FILE), "w", encoding="utf-8") as console:
        proc = subprocess.Popen(
            argv,
            stdout=console,
            stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
            start_new_session=True,
        )
    _process = proc
    paralelo.invalidate_training_cache()
    threading.Thread(target=_reap, args=(proc,), name="reap-entrenamiento", daemon=True).start()


def _reload_agents() -> None:
    routes._agent.cache_clear()
    informes._agent.cache_clear()
    informes._model_stamp.cache_clear()


def _listing() -> list:
    found = []
    for path in modelos.model_files() + modelos.work_files():
        info = modelos.inspect(path)
        modified = datetime.fromtimestamp(os.path.getmtime(path), ZONE).replace(tzinfo=None)
        found.append({
            "ruta": path,
            "modificado": modified.isoformat(timespec="minutes"),
            "enUso": modelos.in_use(path),
            "tipo": modelos.kind_of(path),
            "compatible": info.compatible,
            "motivo": info.reason,
            "oculta": info.hidden,
            "huella": info.digest,
        })
    return sorted(found, key=lambda item: item["modificado"], reverse=True)


def _system() -> dict:
    settings = ajustes.load()
    return {
        **sistema.describe(),
        "procesosMax": sistema.logical_cores(),
        "procesosElegidos": settings.processes,
        "respaldos": settings.backups,
    }


@router.get("")
def estado():
    return _status()


@router.get("/modelos")
def modelos_disponibles():
    return _listing()


@router.delete("/modelos")
def eliminar_modelo(ruta: str):
    """Borra un modelo de models/ (candidato, respaldo o copia de trabajo). Nunca el que usa la web."""
    path = _model_path(ruta)
    if modelos.in_use(path):
        raise HTTPException(status_code=400, detail="Es el modelo que usa la web: aplica otro antes de borrarlo")
    with _lock:
        if _status()["corriendo"]:
            raise HTTPException(status_code=409, detail="Espera a que termine el entrenamiento")
        _remove(path)
    return _listing()


@router.get("/sistema")
def sistema_disponible():
    return _system()


@router.put("/sistema")
def guardar_sistema(body: SystemSettingsRequest):
    limit = sistema.logical_cores()
    if body.procesos is not None and body.procesos > limit:
        raise HTTPException(status_code=400, detail=f"El contenedor solo ve {limit} hilos: elige entre 1 y {limit}")
    ajustes.save(ajustes.SystemSettings(body.procesos, body.respaldos))
    if not is_training_active():
        # El pool del consejo se rehace con el número nuevo: la primera petición no paga el arranque
        threading.Thread(target=routes.warm_up, name="calentar-consejo", daemon=True).start()
    return _system()


@router.post("")
def iniciar(body: TrainingRequest):
    destination = _destination(body.modelo)
    source_name = body.desde or (body.modelo if body.continuar else None)
    source = _existing_model(source_name) if source_name else None
    if os.path.exists(destination) and not (source and modelos.same_path(source, destination)):
        raise HTTPException(
            status_code=400,
            detail="Ese destino ya existe: elige otro nombre o «Parte de» ese mismo modelo para continuarlo",
        )
    if body.dispositivo == "cuda" and not sistema.describe()["gpu"]:
        raise HTTPException(status_code=400, detail="PyTorch no ve ninguna GPU en el contenedor: usa CPU")
    with _lock:
        if _status()["corriendo"]:
            raise HTTPException(status_code=409, detail="Ya hay un entrenamiento en marcha")
        _spawn(body, destination, source)
    return _status()


@router.post("/detener")
def detener(body: Optional[StopTrainingRequest] = None):
    with _lock:
        current = _status()
        if not current["corriendo"]:
            raise HTTPException(status_code=409, detail="No hay ningún entrenamiento en marcha")
        pid = current.get("pid") or (_process.pid if _process is not None else None)
    if pid is None:
        raise HTTPException(status_code=409, detail="No hay ningún entrenamiento en marcha")
    force = (body or StopTrainingRequest()).forzar
    try:
        if force:
            os.killpg(pid, signal.SIGKILL)
        else:
            os.kill(pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    paralelo.invalidate_training_cache()
    return _status()


@router.delete("")
def borrar():
    """
    Borra la corrida que ya no corre: estado, métricas, gráficos, consola y
    copias de trabajo (models/_trabajo/, donde queda el «último» de una
    corrida detenida). Nunca toca models/parchis.pt, candidatos/ ni respaldos/.
    """
    global _process
    with _lock:
        if _status()["corriendo"]:
            raise HTTPException(status_code=409, detail="Detén el entrenamiento antes de borrarlo")
        _clear_folder(REPORTS_FOLDER)
        _clear_folder(modelos.WORK_DIR)
        _process = None
    return _status()


@router.post("/aplicar")
def aplicar(body: ApplyModelRequest):
    """
    Pone un modelo compatible en uso por la web. Antes se guarda el actual
    (modelos.backup: no se copia si esos pesos ya existen en otro archivo) y
    la copia es atómica. Si el elegido ya tiene los mismos pesos, no cambia nada.
    """
    source = _existing_model(body.modelo)
    target = DEFAULT_MODEL_PATH
    saved: Optional[str] = None
    unchanged = False
    with _lock:
        if _status()["corriendo"]:
            raise HTTPException(status_code=409, detail="Espera a que termine el entrenamiento")
        exists = os.path.exists(target)
        unchanged = modelos.same_path(source, target) or (
            exists and modelos.inspect(source).digest == modelos.inspect(target).digest
        )
        if not unchanged:
            if exists:
                saved = modelos.backup(target)
            modelos.atomic_copy(source, target)
        _reload_agents()
    return {"modelo": target, "respaldo": saved, "sinCambios": unchanged}