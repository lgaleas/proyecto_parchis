# backend/main.py
"""
Al arrancar se calienta en segundo plano el pool de búsqueda del consejo
(ai/reparto.py): la primera petición no paga arrancar procesos. Al apagar
(también en cada recarga de uvicorn --reload) se cierra limpio.
"""
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.ai import reparto
from app.api import banca, entrenamiento, informes, routes, trabajos


@asynccontextmanager
async def lifespan(_app: FastAPI):
    threading.Thread(target=routes.warm_up, name="calentar-consejo", daemon=True).start()
    try:
        yield
    finally:
        reparto.close_shared()


app = FastAPI(title="Parchís Backend", lifespan=lifespan)
app.include_router(routes.router)
app.include_router(informes.router)
app.include_router(trabajos.router)
app.include_router(banca.router)
app.include_router(entrenamiento.router)


@app.get("/health")
def health():
    return {"status": "ok"}