# backend/app/journal.py
"""
Qué se guarda de cada partida: tiradas, jugadas, qué recomendaba la IA y
si se siguió, la probabilidad de ganar tras cada paso, el riesgo EXACTO de
cada ficha tuya justo antes de cada turno del rival, el bote de la mesa y
las rotadas máximas que elegiste.

El riesgo exacto es caro (juega el turno entero del rival): se anota UNA vez
por registro (annotate, al registrar). El consejo, que llega después, solo
añade la probabilidad (annotate_probability).
"""

from typing import Dict, Optional

from . import archivo, horas
from .ai.riesgo import exact_capture_risk
from .engine.state import GameState
from .session import GameSession

DANGER_DIGITS = 3


def _round(value: Optional[float], digits: int = 4) -> Optional[float]:
    return None if value is None else round(value, digits)


def _danger(game: GameState, me: str) -> Dict[str, float]:
    """Fichas tuyas con riesgo exacto > 0 en el turno del rival que va a empezar."""
    return {pid: round(p, DANGER_DIGITS) for pid, p in exact_capture_risk(game, me).items() if p > 0}


def ai_note(chosen: Optional[float], best: Optional[float], followed: bool) -> dict:
    """Lo que opinaba la IA de la jugada elegida (para adjuntarla a la entrada)."""
    return {"iaProbabilidad": _round(chosen), "iaMejorProbabilidad": _round(best), "siguioIA": followed}


def annotate_probability(session: GameSession, win_probability: Optional[float]) -> None:
    """Añade a la última entrada tu P(ganar) tras ella (si se conoce)."""
    if win_probability is not None:
        session.annotate(probabilidadGanar=_round(win_probability))


def annotate(session: GameSession, win_probability: Optional[float]) -> None:
    """
    Completa la última entrada con cómo quedó la partida después de ella.
    Las fichas en peligro solo se anotan cuando el rival está a punto de tirar.
    """
    annotate_probability(session, win_probability)
    game = session.turn.game
    if session.me is not None and session.awaiting_roll and game.current_player != session.me:
        session.annotate(fichasEnPeligro=_danger(game, session.me))


def save(game_id: str, session: GameSession) -> str:
    """Guarda la partida entera y devuelve dónde quedó (la carpeta depende del resultado)."""
    mine = [e for e in session.journal if e["tipo"] == "jugada" and e["esMio"]]
    return archivo.save({
        "id": game_id,
        "inicio": session.started_at,
        "zonaHoraria": horas.ZONE_NAME,
        "yo": session.me,
        "empieza": session.first_player,
        "bote": session.stake,
        "rotadasMax": session.max_rotations,
        "ganador": session.turn.game.winner,
        "resumen": {
            "jugadasMias": len(mine),
            "siguiendoIA": sum(e.get("siguioIA") is True for e in mine),
        },
        "jugadas": session.journal,
    })