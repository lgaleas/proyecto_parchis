# backend/app/estadisticas/registro.py
"""
Tu registro de la app (las partidas y victorias que muestra el juego),
opcional y editable, frente a tus partidas jugadas aquí con la IA.

- Escribes lo que marca la app. Se guarda también cuántas partidas
  terminadas había aquí en ese momento (`base`): desde entonces cada
  partida que termines aquí se suma sola. Guardar otra vez los mismos
  números no cambia nada (la diferencia se conserva).
- Sin IA = lo que escribiste − lo que ya estaba registrado aquí. Solo si
  cuadra (si escribiste menos de lo registrado, no se puede saber).
- Igualar: victorias SEGUIDAS para que tu % de la app llegue al % con IA.
  Con p = w/d:  (W + x) / (N + x) ≥ p  ⇔  x ≥ (w·N − W·d) / (d − w).
  None si con la IA nunca perdiste (un 100 % no se iguala).
- Proyección: tu % de la app si las próximas k partidas las ganas al
  ritmo de la IA.
Porcentajes como fracción.
"""

import os
from typing import Optional, Tuple

from .. import archivo, horas

PATH = os.environ.get("PARCHIS_REGISTRO", os.path.join("ajustes", "registro.json"))
PROJECTION_GAMES = 200
PROJECTION_STEP = 10

Count = Tuple[int, int]  # (partidas, ganadas)


def tracked() -> Count:
    """Partidas terminadas aquí con la IA (ganadas + perdidas) y cuántas ganaste."""
    won = len(archivo.game_files((archivo.WON,)))
    lost = len(archivo.game_files((archivo.LOST,)))
    return won + lost, won


def save(games: int, wins: int) -> None:
    base_games, base_wins = tracked()
    archivo.write(PATH, {
        "partidas": games,
        "ganadas": wins,
        "base": {"partidas": base_games, "ganadas": base_wins},
        "fecha": horas.now(),
    })


def clear() -> None:
    try:
        os.remove(PATH)
    except FileNotFoundError:
        pass


def _load() -> Optional[Tuple[Count, Count, Optional[str]]]:
    """(lo que escribiste, lo registrado aquí entonces, cuándo); None si no hay o está roto."""
    try:
        data = archivo.load(PATH)
        written = (int(data["partidas"]), int(data["ganadas"]))
        base = (int(data["base"]["partidas"]), int(data["base"]["ganadas"]))
    except (OSError, ValueError, TypeError, KeyError):
        return None
    if written[0] < 1 or not 0 <= written[1] <= written[0]:
        return None
    return written, base, data.get("fecha")


def _rate(count: Count) -> dict:
    games, wins = count
    return {"partidas": games, "ganadas": wins, "porcentaje": wins / games if games else None}


def wins_to_match(app: Count, ai: Count) -> Optional[int]:
    """Victorias seguidas para que el % de `app` iguale al de `ai`; None si es imposible."""
    games, wins = app
    ai_games, ai_wins = ai
    losses = ai_games - ai_wins
    if not losses:
        return 0 if wins == games else None
    need = ai_wins * games - wins * ai_games
    return max(0, -(-need // losses))


def summary() -> dict:
    """Todo lo que dibuja la UI, ya calculado."""
    ai = tracked()
    result = {
        "conIA": _rate(ai),
        "app": None,
        "sinIA": None,
        "igualar": None,
        "proyeccion": [],
        "fecha": None,
    }
    saved = _load()
    if saved is None:
        return result

    (games, wins), (base_games, base_wins), date = saved
    app_games = max(0, games + ai[0] - base_games)
    app_wins = min(app_games, max(0, wins + ai[1] - base_wins))
    alone_games, alone_wins = games - base_games, wins - base_wins
    result.update(app=_rate((app_games, app_wins)), fecha=date)
    if alone_games > 0 and 0 <= alone_wins <= alone_games:
        result["sinIA"] = _rate((alone_games, alone_wins))

    if ai[0] and app_games:
        result["igualar"] = {"victorias": wins_to_match((app_games, app_wins), ai)}
        p = ai[1] / ai[0]
        result["proyeccion"] = [
            {"partidas": k, "porcentaje": (app_wins + p * k) / (app_games + k)}
            for k in range(0, PROJECTION_GAMES + 1, PROJECTION_STEP)
        ]
    return result