# backend/app/api/trabajos.py
"""
Informes LENTOS para la UI (simulan partidas hasta el final, con procesos):

    POST /informes/calibracion               lanza la calibración del medidor
    GET  /informes/calibracion               estado y resultado
    POST /informes/comparacion               lanza la comparación de dos modelos
    GET  /informes/comparacion               estado y resultado
    POST /informes/gemas                     lanza la calibración del precio de las gemas
    GET  /informes/gemas                     estado y resultado
    POST /informes/fuerza                    mide la fuerza de un modelo (partidas por pares)
    GET  /informes/fuerza                    estado y resultado
    POST /informes/rendimiento               mide el ritmo del autojuego, el barrido de procesos o el consejo
    GET  /informes/rendimiento               estado y resultado
    POST /informes/partidas/{id}/analisis    lanza el análisis de una partida
    GET  /informes/partidas/{id}/analisis    estado y resultado

Cada informe corre en un hilo y se consulta por estado. Solo hay uno en marcha a
la vez (comparten los procesos de app/paralelo.py): si se pide otro, 409. Todas
las respuestas llevan {clave, estado, inicio, fin, resultado, mensaje}; `estado`
es inactivo, corriendo, terminado o error. El análisis de una partida además se
guarda junto a ella y llega en `analisis` de GET /informes/partidas/{id}.
Los resultados viven en memoria: tras reiniciar el servidor se vuelven a lanzar.
Calibrar las gemas guarda models/gemas.json y el consejo usa el precio nuevo
al momento (se vacía la caché de precios de routes). Guardar un barrido de
rendimiento no necesita vaciar nada: paralelo.processes() lo lee en cada uso.
El rendimiento no se lanza con un entrenamiento en marcha: las cifras saldrían falseadas.
"""

import threading
from typing import Callable, Dict, Optional, Sequence

from fastapi import APIRouter, HTTPException

from ..ai.agent import DEFAULT_MODEL_PATH
from ..analizar import analyze_game
from ..calibrar import calibrate
from ..comparar import compare_models
from ..estadisticas.gemas import calibrate_gems
from ..horas import now
from ..reportes import game_paths
from ..training.evaluate import evaluate_model
from ..training.rendimiento import measure_performance
from . import routes
from .entrenamiento import _existing_model, is_training_active
from .informes import _path_of
from .schemas import AnalysisRequest, CalibrationRequest, ComparisonRequest, PerformanceRequest, StrengthRequest

router = APIRouter(prefix="/informes", tags=["informes lentos"])

CALIBRATION, COMPARISON, GEMS, STRENGTH, PERFORMANCE, ANALYSIS = (
    "calibracion", "comparacion", "gemas", "fuerza", "rendimiento", "analisis",
)
IDLE, RUNNING, DONE, FAILED = "inactivo", "corriendo", "terminado", "error"

_jobs: Dict[str, dict] = {}
_running: Optional[str] = None
_lock = threading.Lock()


def _status(key: str) -> dict:
    idle = {"estado": IDLE, "inicio": None, "fin": None, "resultado": None, "mensaje": ""}
    with _lock:
        return {"clave": key, **_jobs.get(key, idle)}


def _run(key: str, task: Callable[[], dict]) -> None:
    global _running
    try:
        update = {"estado": DONE, "resultado": task(), "mensaje": ""}
    except (Exception, SystemExit) as exc:
        update = {"estado": FAILED, "resultado": None, "mensaje": str(exc) or type(exc).__name__}
    with _lock:
        _jobs[key].update(update, fin=now())
        _running = None


def _launch(key: str, task: Callable[[], dict]) -> dict:
    global _running
    with _lock:
        if _running is not None:
            raise HTTPException(status_code=409, detail="Ya hay un informe lento en marcha: espera a que termine")
        _running = key
        _jobs[key] = {"estado": RUNNING, "inicio": now(), "fin": None, "resultado": None, "mensaje": ""}
    threading.Thread(target=_run, args=(key, task), name=f"informe-{key}", daemon=True).start()
    return _status(key)


def _games(include_open: bool = False) -> list:
    paths = game_paths([], include_open)
    if not paths:
        raise HTTPException(status_code=409, detail="No hay partidas terminadas que revisar")
    return paths


def _calibrate_gems(paths: Sequence[str], model: str) -> dict:
    result = calibrate_gems(paths, model)
    routes._gem_costs.cache_clear()  # el consejo usa el precio nuevo sin reiniciar el servidor
    return result


@router.get("/calibracion")
def ver_calibracion():
    return _status(CALIBRATION)


@router.post("/calibracion")
def lanzar_calibracion(body: Optional[CalibrationRequest] = None):
    body = body or CalibrationRequest()
    model = _existing_model(DEFAULT_MODEL_PATH)
    paths = _games()
    return _launch(CALIBRATION, lambda: calibrate(paths, model, body.simulaciones, body.cada, body.semilla))


@router.get("/comparacion")
def ver_comparacion():
    return _status(COMPARISON)


@router.post("/comparacion")
def lanzar_comparacion(body: ComparisonRequest):
    new = _existing_model(body.nuevo)
    old = _existing_model(body.viejo or DEFAULT_MODEL_PATH)
    judge = _existing_model(body.juez) if body.juez else None
    paths = _games(body.incompletas)
    return _launch(
        COMPARISON,
        lambda: compare_models(
            paths, new, old, body.ejemplos, body.simulaciones, body.maximo, judge, body.semilla,
        ),
    )


@router.get("/gemas")
def ver_gemas():
    return _status(GEMS)


@router.post("/gemas")
def lanzar_gemas():
    model = _existing_model(DEFAULT_MODEL_PATH)
    paths = _games()
    return _launch(GEMS, lambda: _calibrate_gems(paths, model))


@router.get("/fuerza")
def ver_fuerza():
    return _status(STRENGTH)


@router.post("/fuerza")
def lanzar_fuerza(body: StrengthRequest):
    model = _existing_model(body.modelo or DEFAULT_MODEL_PATH)
    rival = _existing_model(body.rival) if body.rival else None
    return _launch(
        STRENGTH,
        lambda: evaluate_model(
            model, body.partidas, body.semilla, body.profundidad, rival, body.profundidadRival, body.azar,
        ),
    )


@router.get("/rendimiento")
def ver_rendimiento():
    return _status(PERFORMANCE)


@router.post("/rendimiento")
def lanzar_rendimiento(body: Optional[PerformanceRequest] = None):
    body = body or PerformanceRequest()
    model = _existing_model(body.modelo or DEFAULT_MODEL_PATH)
    if is_training_active():
        raise HTTPException(status_code=409, detail="Hay un entrenamiento en marcha: las cifras saldrían falseadas")
    return _launch(
        PERFORMANCE,
        lambda: measure_performance(
            body.prueba, model, body.procesos, body.puntos, body.partidasPorProceso, body.guardar, body.semilla,
        ),
    )


@router.get("/partidas/{game_id}/analisis")
def ver_analisis(game_id: str):
    _path_of(game_id)
    return _status(f"{ANALYSIS}:{game_id}")


@router.post("/partidas/{game_id}/analisis")
def lanzar_analisis(game_id: str, body: Optional[AnalysisRequest] = None):
    body = body or AnalysisRequest()
    path = _path_of(game_id)
    model = _existing_model(DEFAULT_MODEL_PATH)
    return _launch(
        f"{ANALYSIS}:{game_id}",
        lambda: analyze_game(
            path, model, body.simulaciones, body.tiradas, body.lineas, body.profundidad, body.semilla,
        ),
    )