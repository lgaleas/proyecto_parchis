# backend/app/api/routes.py
"""
Endpoints de partidas: una capa fina sobre GameSession. Aquí se decide QUÉ
consejo dar; cómo se envía lo decide serializers.py.

Dos tiempos, para que registrar dados y jugadas nunca espere a la IA:
1. Toda operación responde AL INSTANTE con el estado y `pensando: true`.
2. El consejo se pide aparte a GET /{id}/consejo y se cancela si la partida cambia.

Registrar una jugada nunca calcula consejo: si la IA ya analizó esa tirada
(lo hizo /consejo), se anota qué opinaba; si aún estaba pensando, la jugada
se registra sin nota (no cuenta en "siguiendo a la IA").
"""

import os
import random
import threading
import uuid
from functools import lru_cache
from typing import Callable, Dict, NamedTuple, Optional, Tuple

from fastapi import APIRouter, HTTPException, Response

from .. import archivo, journal
from ..ai import gemas, reparto
from ..ai.agent import DEFAULT_MODEL_PATH, Agent, Cancelled, RollAnalysis, load_agent
from ..ai.dice_guide import DiceGuide, dice_guide
from ..ai.rotadas import GemCosts, Gems, fixed_costs
from ..engine.engine import Action, TurnState
from ..replay import restore
from ..session import GameSession
from .schemas import (
    AbandonRequest,
    AdjustRequest,
    NewGameRequest,
    PlayRequest,
    RollDiceRequest,
    RotationsRequest,
    StepsRequest,
)
from .serializers import Advice, state_json

router = APIRouter(prefix="/partidas", tags=["partidas"])

MAX_ACTIVE_SESSIONS = 64
_sessions: Dict[str, GameSession] = {}
_lock = threading.RLock()

DEPTH = int(os.environ.get("PARCHIS_PROFUNDIDAD", "2"))
GUIDE_DEPTH = max(DEPTH, 1)
NO_ADVICE = Advice(None, None, None)


class _Revision(NamedTuple):
    number: int
    stale: threading.Event


_revisions: Dict[str, _Revision] = {}


def _revision(game_id: str) -> _Revision:
    return _revisions.setdefault(game_id, _Revision(0, threading.Event()))


def _bump(game_id: str) -> None:
    """La partida cambió: corta el consejo que se esté calculando y abre otra revisión."""
    old = _revision(game_id)
    old.stale.set()
    _revisions[game_id] = _Revision(old.number + 1, threading.Event())


def _store_session(game_id: str, session: GameSession) -> None:
    """Mantiene acotado el número de sesiones en RAM (LRU simple)."""
    _sessions.pop(game_id, None)
    while len(_sessions) >= MAX_ACTIVE_SESSIONS:
        oldest = next(iter(_sessions))
        del _sessions[oldest]
        old_rev = _revisions.pop(oldest, None)
        if old_rev is not None:
            old_rev.stale.set()
    _sessions[game_id] = session


@lru_cache(maxsize=1)
def _agent() -> Optional[Agent]:
    agent = load_agent(depth=DEPTH)
    if agent is not None and DEPTH > 0:
        agent.parallel = reparto.WebPool(DEFAULT_MODEL_PATH)
    return agent


def warm_up() -> None:
    """Arranca el pool del consejo en segundo plano (main.py)."""
    try:
        agent = _agent()
        if agent is not None and agent.parallel is not None:
            agent.parallel.warm()
    except Exception:
        pass


@lru_cache(maxsize=1)
def _gem_costs() -> GemCosts:
    calibration = gemas.load()
    return fixed_costs if calibration is None else calibration.costs


def _get(game_id: str) -> GameSession:
    """La partida en memoria o, si el servidor se reinició, reconstruida desde su archivo."""
    session = _sessions.get(game_id)
    if session is not None:
        _store_session(game_id, session)
        return session
    try:
        uuid.UUID(game_id)
    except ValueError:
        raise HTTPException(status_code=404, detail="Partida no encontrada") from None
    path = archivo.find(game_id)
    if path is None:
        raise HTTPException(status_code=404, detail="Partida no encontrada")
    try:
        session = restore(archivo.load(path))
    except (ValueError, KeyError) as exc:
        raise HTTPException(status_code=409, detail=f"La partida guardada no se puede rejugar: {exc}") from exc
    _store_session(game_id, session)
    return session


class Snapshot(NamedTuple):
    turn: TurnState
    me: Optional[str]
    gems_left: int


def _snapshot(session: GameSession) -> Snapshot:
    return Snapshot(session.turn, session.me, session.rotations_left)


def _gems(snap: Snapshot) -> Gems:
    return Gems(snap.me, snap.gems_left, _gem_costs())


def _deciding(snap: Snapshot) -> bool:
    """¿Te toca decidir cómo jugar tu tirada?"""
    return snap.turn.pending is not None and snap.turn.game.current_player == snap.me


def _my_analysis(snap: Snapshot) -> Optional[RollAnalysis]:
    agent = _agent()
    if agent is None or not _deciding(snap):
        return None
    return agent.analyze(snap.turn, gems=_gems(snap))


def _my_dice_guide(snap: Snapshot) -> Optional[DiceGuide]:
    agent, game = _agent(), snap.turn.game
    awaiting_roll = snap.turn.pending is None and not game.is_game_over
    if agent is None or not snap.gems_left or not awaiting_roll or game.current_player != snap.me:
        return None
    return dice_guide(agent, game, snap.me, GUIDE_DEPTH, rotations_left=snap.gems_left, costs=_gem_costs())


def _win_probability(snap: Snapshot, analysis: Optional[RollAnalysis]) -> Optional[float]:
    agent = _agent()
    if agent is None or snap.me is None:
        return None
    ranking = analysis.ranking() if analysis is not None else None
    return agent.position_value(snap.turn, snap.me, ranking)


def _advice(snap: Snapshot) -> Advice:
    analysis = _my_analysis(snap)
    return Advice(analysis, _win_probability(snap, analysis), _my_dice_guide(snap))


def _think(snap: Snapshot, stale: threading.Event) -> Advice:
    agent = _agent()
    if agent is None:
        return _advice(snap)
    with agent.cancellable(stale):
        return _advice(snap)


def _instant_advice(snap: Snapshot) -> Tuple[Advice, bool]:
    if _agent() is not None and not snap.turn.game.is_game_over:
        return NO_ADVICE, True
    return _advice(snap), False


def _ai_note_for(session: GameSession, action: Action) -> dict:
    """Lo que opinaba la IA de la jugada, solo si ya lo había pensado (nunca calcula ni espera)."""
    agent, snap = _agent(), _snapshot(session)
    if agent is None or not _deciding(snap):
        return {}
    analysis = agent.recall(snap.turn, gems=_gems(snap))
    if analysis is None:
        return {}
    ranking = analysis.ranking()
    chosen = next((r.win_probability for r in ranking if r.action == action), None)
    return journal.ai_note(chosen, ranking[0].win_probability, action == ranking[0].action)


def _respond(game_id: str, session: GameSession) -> dict:
    advice, thinking = _instant_advice(_snapshot(session))
    journal.annotate(session, advice.probability)
    journal.save(game_id, session)
    return state_json(game_id, session, advice, _revision(game_id).number, thinking)


def _apply(game_id: str, operation: Callable[[GameSession], object]) -> dict:
    with _lock:
        session = _get(game_id)
        try:
            operation(session)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        _bump(game_id)
        return _respond(game_id, session)


def _undo(session: GameSession, steps: int) -> None:
    if not session.can_undo:
        raise ValueError("No hay nada que deshacer")
    if steps > len(session.journal):
        raise ValueError(f"Solo se pueden deshacer {len(session.journal)} registros")
    for _ in range(steps):
        session.undo()


def _redo(session: GameSession, steps: int) -> None:
    available = len(session.redoable)
    if not available:
        raise ValueError("No hay nada que rehacer")
    if steps > available:
        raise ValueError(f"Solo se pueden rehacer {available} registros")
    for _ in range(steps):
        session.redo()


def _set_max_rotations(session: GameSession, maximum: int) -> None:
    used = session.rotations_used
    if maximum < used:
        raise ValueError(f"Ya gastaste {used} rotadas: el máximo no puede ser menor")
    session.max_rotations = maximum


@router.post("")
def crear_partida(body: Optional[NewGameRequest] = None):
    body = body or NewGameRequest()
    game_id = str(uuid.uuid4())
    with _lock:
        session = GameSession(body.primero, body.yo, body.bote, body.rotadasMax)
        _store_session(game_id, session)
        return _respond(game_id, session)


@router.get("/{game_id}")
def obtener_partida(game_id: str):
    with _lock:
        session = _get(game_id)
        advice, thinking = _instant_advice(_snapshot(session))
        return state_json(game_id, session, advice, _revision(game_id).number, thinking)


@router.get("/{game_id}/consejo")
def consejo(game_id: str):
    with _lock:
        snap, revision = _snapshot(_get(game_id)), _revision(game_id)
    try:
        advice = _think(snap, revision.stale)
    except Cancelled:
        return Response(status_code=204)
    with _lock:
        if revision.stale.is_set():
            return Response(status_code=204)
        session = _get(game_id)
        journal.annotate_probability(session, advice.probability)
        journal.save(game_id, session)
        return state_json(game_id, session, advice, revision.number, False)


@router.post("/{game_id}/tirar")
def tirar_dados(game_id: str, body: RollDiceRequest):
    dice1 = random.randint(1, 6) if body.dice1 is None else body.dice1
    dice2 = random.randint(1, 6) if body.dice2 is None else body.dice2
    return _apply(game_id, lambda session: session.roll(dice1, dice2, body.rotadas))


@router.post("/{game_id}/jugar")
def jugar(game_id: str, body: PlayRequest):
    def operation(session: GameSession) -> None:
        action = session.action_at(body.indice)
        session.play(action, _ai_note_for(session, action))

    return _apply(game_id, operation)


@router.post("/{game_id}/seguir")
def seguir_plan(game_id: str):
    def follow(session: GameSession) -> None:
        analysis = _my_analysis(_snapshot(session))
        if analysis is None:
            raise ValueError("No hay modelo, no es tu turno o no hay ninguna decisión pendiente")
        session.follow([
            (r.action, journal.ai_note(r.win_probability, r.win_probability, True)) for _, r in analysis.plan()
        ])

    return _apply(game_id, follow)


@router.post("/{game_id}/rotadas")
def cambiar_rotadas(game_id: str, body: RotationsRequest):
    return _apply(game_id, lambda session: _set_max_rotations(session, body.rotadasMax))


@router.post("/{game_id}/ajustar")
def ajustar(game_id: str, body: AdjustRequest):
    return _apply(game_id, lambda session: session.adjust(body.fichas, body.turno))


@router.post("/{game_id}/abandonar")
def abandonar(game_id: str, body: AbandonRequest):
    return _apply(game_id, lambda session: session.abandon(body.ganador))


@router.post("/{game_id}/deshacer")
def deshacer(game_id: str, body: Optional[StepsRequest] = None):
    steps = (body or StepsRequest()).pasos
    return _apply(game_id, lambda session: _undo(session, steps))


@router.post("/{game_id}/rehacer")
def rehacer(game_id: str, body: Optional[StepsRequest] = None):
    steps = (body or StepsRequest()).pasos
    return _apply(game_id, lambda session: _redo(session, steps))