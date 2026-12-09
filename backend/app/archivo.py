# backend/app/archivo.py
"""
Archivo de partidas en disco, una carpeta por resultado:

    partidas/ganadas/   partidas/perdidas/   partidas/incompletas/
    partidas/descartadas/   (a mano: partidas mal registradas; nadie las lee)

Cada partida es un JSON que se reescribe entero tras cada cambio, de forma
atómica (si el proceso muere a mitad, el archivo anterior queda intacto).
Si cambia de resultado (la ganas, o deshaces la jugada que ganó), el
archivo se mueve a su carpeta junto con su análisis (*.analisis.json).
"""

import glob
import json
import os
import tempfile
from typing import List, Optional, Sequence

GAMES_DIR = os.environ.get("PARCHIS_PARTIDAS", "partidas")
WON, LOST, OPEN = "ganadas", "perdidas", "incompletas"
STATUSES = (WON, LOST, OPEN)
ANALYSIS_SUFFIX = ".analisis.json"
ID_PREFIX = 8
FILE_MODE = 0o644


def status_of(data: dict) -> str:
    winner = data.get("ganador")
    if winner is None:
        return OPEN
    return WON if winner == data["yo"] else LOST


def file_name(data: dict) -> str:
    return f"{data['inicio'].replace(':', '-')}_{data['id'][:ID_PREFIX]}.json"


def analysis_path(game_path: str) -> str:
    root, _ = os.path.splitext(game_path)
    return root + ANALYSIS_SUFFIX


def is_game_file(path: str) -> bool:
    return path.endswith(".json") and not path.endswith(ANALYSIS_SUFFIX)


def load(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def write(path: str, data: dict) -> None:
    """Escribe un JSON de forma atómica limpiando el temporal si algo falla."""
    folder = os.path.dirname(path) or "."
    os.makedirs(folder, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=folder, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.chmod(tmp, FILE_MODE)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise


def _move(source: str, target: str) -> None:
    if os.path.exists(source):
        os.makedirs(os.path.dirname(target), exist_ok=True)
        os.replace(source, target)


def save(data: dict) -> str:
    """Guarda la partida en la carpeta de su resultado y quita la copia que hubiera en otra."""
    name = file_name(data)
    path = os.path.join(GAMES_DIR, status_of(data), name)
    write(path, data)
    for status in STATUSES:
        old = os.path.join(GAMES_DIR, status, name)
        if old != path and os.path.exists(old):
            os.remove(old)
            _move(analysis_path(old), analysis_path(path))
    return path


def find(game_id: str) -> Optional[str]:
    """Archivo de la partida con ese id, esté en la carpeta que esté; None si no existe."""
    pattern = f"*_{glob.escape(game_id[:ID_PREFIX])}.json"
    for status in STATUSES:
        for path in glob.glob(os.path.join(GAMES_DIR, status, pattern)):
            try:
                if load(path).get("id") == game_id:
                    return path
            except (OSError, ValueError):
                continue
    return None


def game_files(statuses: Sequence[str] = STATUSES) -> List[str]:
    """Partidas de esas carpetas, de la más antigua a la más nueva."""
    paths = [p for status in statuses for p in glob.glob(os.path.join(GAMES_DIR, status, "*.json"))]
    return sorted((p for p in paths if is_game_file(p)), key=os.path.basename)