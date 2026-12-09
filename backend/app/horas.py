# backend/app/horas.py
"""
Horas del sistema, siempre en hora de Ecuador (UTC−5, sin horario de verano).
El contenedor corre en UTC: aquí se fija la zona para todo el backend.
"""

from datetime import datetime, timedelta, timezone

ZONE_NAME = "America/Guayaquil"
ZONE = timezone(timedelta(hours=-5), ZONE_NAME)


def now() -> str:
    """La hora actual de Ecuador, sin zona y al segundo."""
    return datetime.now(ZONE).replace(tzinfo=None).isoformat(timespec="seconds")