# backend/app/api/informes.py
"""
Informes para la UI: los números de estadisticas/metricas.py, como JSON listo para dibujar. La UI dibuja sus
propios gráficos.

    GET    /informes/estadisticas?incompletas=false&medir=false   al momento: nunca usa la red
    GET    /informes/estadisticas?incompletas=false&medir=true    mide con la red las que falten (lento)
    GET    /informes/progreso?incompletas=false                   cuántas partidas están ya medidas
    GET    /informes/partidas/{id}                                suerte y errores de una partida (la mide si hace falta)
    GET    /informes/partidas/{id}/repeticion                     la partida paso a paso, con el tablero (al momento)
    PUT    /informes/registro                                     guarda tus partidas y victorias de la app
    DELETE /informes/registro                                     las borra

Lo rápido y lo lento:
- Sin medir, cada partida se rejuega con el motor (milisegundos): resultados,
  dados, fichas expuestas, botes, lista de partidas, medidor y repetición.
- Medir = valorar cada tirada con la red (segundos por partida): suerte,
  errores, ventaja, nivel y coherencia. NUNCA se hace solo: lo pide la UI
  (botón «Actualizar») o el detalle de una partida.
- El informe rápido usa las medidas que ya existen y deja el resto sin
  medir; `medicion` dice cuántas faltan (la UI lo muestra como «desactualizado»).

`registro` (estadisticas/registro.py) va siempre en las estadísticas: tu %
con la IA y, si escribiste tu registro de la app, tu % real, el % sin IA,
las victorias que faltan para igualar y la proyección. PUT y DELETE
devuelven ese mismo bloque.

Sin modelo, `modelo` es false y lo medido llega a null. Sin partidas, se
responde 200 con ceros y listas vacías.
"""

import os
import uuid
from functools import lru_cache
from typing import Optional, Sequence

from fastapi import APIRouter, HTTPException

from .. import archivo
from ..ai.agent import DEFAULT_MODEL_PATH, load_agent
from ..estadisticas import registro
from ..replay import walk
from ..reportes import game_paths
from . import informes_json as view
from .medidas import CACHE_FILE, MeasureCache
from .schemas import RecordRequest

router = APIRouter(prefix="/informes", tags=["informes"])


@lru_cache(maxsize=1)
def _agent():
    """Profundidad 0: las estadísticas miden con la red sin buscar. Reinicia tras entrenar."""
    return load_agent(depth=0)


@lru_cache(maxsize=1)
def _model_stamp() -> Optional[float]:
    """Identifica el modelo cargado: con otro modelo, las medidas guardadas ya no valen."""
    try:
        return os.path.getmtime(DEFAULT_MODEL_PATH)
    except OSError:
        return None


_quick = MeasureCache(measured=False, agent=_agent, model_stamp=_model_stamp)
_full = MeasureCache(measured=True, agent=_agent, model_stamp=_model_stamp, store=CACHE_FILE)


def _measurement(paths: Sequence[str]) -> dict:
    return {"total": len(paths), "medidas": sum(_full.fresh(p) for p in paths)}


def _path_of(game_id: str) -> str:
    try:
        uuid.UUID(game_id)
    except ValueError:
        raise HTTPException(status_code=404, detail="Partida no encontrada") from None
    path = archivo.find(game_id)
    if path is None:
        raise HTTPException(status_code=404, detail="Partida no encontrada")
    return path


def _analysis(path: str) -> Optional[list]:
    """Tiradas revisadas con el análisis simulado, si se analizó la partida."""
    try:
        return archivo.load(archivo.analysis_path(path))["tiradas"]
    except (OSError, ValueError, KeyError):
        return None


@router.get("/estadisticas")
def estadisticas(incompletas: bool = False, medir: bool = False):
    """
    medir=false: al momento; usa las medidas que ya hay y el resto sin medir.
    medir=true: mide antes las que falten, en paralelo (lento solo la primera vez).
    """
    paths = game_paths([], incompletas)
    has_model = _agent() is not None
    measure = medir and has_model
    if measure:
        _full.measure_all(paths)
    games = []
    for path in paths:
        game = _full.get(path) if measure else (_full.cached(path) or _quick.get(path))
        if game is not None:
            games.append(game)
    games.sort(key=lambda g: g.started)
    return {**view.statistics(games, has_model, _measurement(paths)), "registro": registro.summary()}


@router.get("/progreso")
def progreso(incompletas: bool = False):
    """Cuántas partidas están ya medidas con la red (para la barra de progreso de la UI)."""
    return {"modelo": _agent() is not None, **_measurement(game_paths([], incompletas))}


@router.put("/registro")
def guardar_registro(body: RecordRequest):
    """Lo que marca la app. Desde ahora se le suman solas las partidas que termines aquí."""
    registro.save(body.partidas, body.ganadas)
    return registro.summary()


@router.delete("/registro")
def borrar_registro():
    registro.clear()
    return registro.summary()


@router.get("/partidas/{game_id}")
def partida(game_id: str):
    """Suerte y errores de UNA partida: si aún no estaba medida, se mide ahora (unos segundos)."""
    path = _path_of(game_id)
    game = _full.get(path) if _agent() is not None else _quick.get(path)
    _full.save()
    if game is None:
        raise HTTPException(status_code=409, detail="La partida guardada no se puede rejugar con el motor actual")

    rivals = [
        g for g in (_full.cached(p) for p in game_paths([]))
        if g is not None and g.level(False) is not None
    ]
    return view.game_detail(game, rivals, _analysis(path))


@router.get("/partidas/{game_id}/repeticion")
def repeticion(game_id: str):
    """La partida paso a paso (sin la red: al momento): cada registro del diario y cómo quedó el tablero."""
    data = archivo.load(_path_of(game_id))
    try:
        steps = list(walk(data))
    except (ValueError, KeyError) as exc:
        raise HTTPException(status_code=409, detail=f"La partida guardada no se puede rejugar: {exc}") from exc
    return view.replay(data, game_id, steps)