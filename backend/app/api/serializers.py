# backend/app/api/serializers.py
"""
El estado de la partida tal como lo recibe el frontend: solo datos (fichas,
jugadas con origen/destino y camino exacto, eventos en bruto, consejo de la
IA). Los textos los compone el frontend. Las opciones van en el orden de la
IA: la primera es siempre el primer paso del plan.

`dados` y `dadosUsados` solo llevan valor mientras hay una tirada a medio
jugar; esperando dados van a null (los últimos de cada uno: `ultimosDados`).

`pensando` = true: el consejo de la IA aún no está (decision.plan, guiaDados
y probabilidadGanar vienen vacíos) y se pide a /consejo. `revision` cambia
con cada cambio de la partida: el frontend la usa para saber si algo sigue
siendo "el mismo estado".
"""

from typing import NamedTuple, Optional

from ..ai.agent import RankedAction, RollAnalysis
from ..ai.dice_guide import DiceGroup, DiceGuide, DiceRule
from ..engine.constants import PLAYERS
from ..engine.engine import Action, TurnState
from ..engine.state import GameState
from ..session import GameSession, Option, options_for

HISTORY_SIZE = 12  # registros recientes que se envían (historial y "deshacer hasta aquí")


class Advice(NamedTuple):
    """Todo el consejo de la IA de una respuesta (se calcula una sola vez)."""
    analysis: Optional[RollAnalysis]  # tu tirada, si estás decidiendo
    probability: Optional[float]      # tu P(ganar) para el medidor
    dice_guide: Optional[DiceGuide]   # qué buscar, si vas a tirar tú


def board_json(game: GameState) -> dict:
    """Dónde está cada ficha de los dos jugadores (lo usan la partida en curso y las repeticiones)."""
    return {
        player: [{"id": p.id, "position": p.position, "homeSlot": p.home_slot} for p in game.player_pieces(player)]
        for player in PLAYERS
    }


def _option_of(turn: TurnState, action: Action) -> Option:
    return next(o for o in options_for(turn) if o.action == action)


def _option_json(o: Option, ranked: Optional[RankedAction]) -> dict:
    return {
        "indice": o.index,
        "ficha": o.action.piece_id,
        "origen": o.origin,
        "destino": o.destination,
        "camino": list(o.path),  # para dibujar la flecha por las casillas reales
        "pasos": o.steps,
        "esBono": o.action.die_num is None,
        "captura": o.captured_id,
        "probabilidad": ranked.win_probability if ranked is not None else None,
        # Valorada a menos profundidad que la recomendada: solo orientativa
        "aproximada": ranked is not None and ranked.rough,
    }


def _decision(session: GameSession, analysis: Optional[RollAnalysis]) -> Optional[dict]:
    pending = session.turn.pending
    if pending is None:
        return None
    ranking = analysis.ranking() if analysis is not None else []
    by_action = {r.action: r for r in ranking}
    place_in_ranking = {r.action: i for i, r in enumerate(ranking)}
    # En el orden de la IA (la 1 es el primer paso del plan); lo no valorado, al final en el orden del motor
    options = sorted(session.options(), key=lambda o: place_in_ranking.get(o.action, len(ranking)))
    plan = [] if analysis is None else [_option_json(_option_of(t, r.action), r) for t, r in analysis.plan()]
    return {
        "tipo": pending.kind,
        "bono": pending.bonus_steps,
        "obligado": pending.forced,
        "opciones": [_option_json(o, by_action.get(o.action)) for o in options],
        "plan": plan,
    }


def _group_json(group: DiceGroup) -> dict:
    return {"tipo": group.kind, "valor": group.value, "dados": [list(d) for d in sorted(group.dice)]}


def _rule_json(rule: Optional[DiceRule]) -> Optional[dict]:
    if rule is None:
        return None
    return {"accion": rule.action, "grupos": [_group_json(g) for g in rule.groups]}


def _dice_guide_json(guide: Optional[DiceGuide]) -> Optional[dict]:
    if guide is None:
        return None
    best = guide.faces[0]
    return {
        "media": guide.expected,
        "mediaConRotadas": guide.with_rotations,  # lo que vale tirar contando con tus gemas
        "umbral": guide.margin,  # lo que tiene que quitarte una tirada para que compense rotarla
        # umbrales[k - 1] = umbral si te quedaran k rotadas (para segundas rotadas en la misma tirada)
        "umbrales": list(guide.thresholds),
        "numero": {"numero": best.face, "diferencia": best.gain},
        "regla": _rule_json(guide.rule),
        "evitarDobles": guide.avoid_doubles,
        "tiradas": [
            {"dados": list(r.dice), "probabilidad": r.win_probability, "diferencia": r.gain}
            for r in guide.rolls
        ],
    }


def _last_dice(session: GameSession) -> dict:
    """Últimos dados que sacó cada uno (para las esquinas del tablero); None si aún no tiró."""
    last = {player: None for player in PLAYERS}
    for entry in session.journal:
        if entry["tipo"] == "tirada":
            last[entry["jugador"]] = entry["dados"]
    return last


def state_json(game_id: str, session: GameSession, advice: Advice, revision: int, thinking: bool) -> dict:
    turn = session.turn
    game = turn.game
    rolling = turn.pending is not None  # hay una tirada a medio jugar
    return {
        "id": game_id,
        "revision": revision,
        "pensando": thinking,
        "jugadorActual": game.current_player,
        "ganador": game.winner,
        "bote": session.stake,
        "esperandoDados": session.awaiting_roll,
        "dados": [turn.dice_values.dice1, turn.dice_values.dice2] if rolling else None,
        "dadosUsados": [turn.dice_used.dice1, turn.dice_used.dice2] if rolling else None,
        "doblesSeguidos": game.consecutive_doubles,
        "ultimaMovida": game.last_moved_piece_id,
        "fichas": board_json(game),
        "decision": _decision(session, advice.analysis),
        "guiaDados": _dice_guide_json(advice.dice_guide),
        "rotadasMax": session.max_rotations,
        "rotadasRestantes": session.rotations_left,
        "probabilidadGanar": advice.probability,
        "tendencia": [e["probabilidadGanar"] for e in session.journal if "probabilidadGanar" in e],
        "ultimosDados": _last_dice(session),
        "historial": session.journal[-HISTORY_SIZE:],
        "porRehacer": session.redoable,  # del próximo al más lejano
        "eventos": list(session.last_events),
        "puedeDeshacer": session.can_undo,
    }