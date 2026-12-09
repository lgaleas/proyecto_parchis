# backend/app/engine/engine.py
"""
Orquestador de una tirada completa de Parchís sobre las reglas puras de rules.py.
Todo son funciones puras sobre estados inmutables:

    turn = roll_dice(game, d1, d2)   # resuelve todo lo automático
    legal_actions(turn)              # opciones, si hay decisión pendiente
    turn = play(turn, action)        # aplica una opción y sigue resolviendo

Rendimiento: para saber QUÉ fichas pueden moverse se usa rules.landing (sin
construir nada) y las fichas por casilla se cuentan una vez por decisión. Solo
la jugada que de verdad se aplica pasa por move_piece_on_board.
"""

from dataclasses import dataclass
from typing import List, Literal, Optional, Tuple

from .constants import HOME_RUN_LENGTH
from .rules import (
    AutoAction,
    DiceUsed,
    DiceValues,
    ValidMovesResult,
    calculate_valid_moves,
    capture_piece_to_home,
    check_win_condition,
    crowd_of,
    get_player_from_piece_id,
    get_prefix_from_player,
    landing,
    move_piece_on_board,
    take_piece_out_of_home,
)
from .state import GameState, Piece, evolve

MAX_CONSECUTIVE_DOUBLES = 3
META_BONUS_STEPS = 10
CAPTURE_BONUS_STEPS = 20
FIVE = 5
DIE_FACES = range(1, 7)


@dataclass(frozen=True)
class Action:
    piece_id: str
    die_num: Optional[int]


@dataclass(frozen=True)
class PendingChoice:
    kind: Literal["move", "bonus"]
    actions: Tuple[Action, ...]
    bonus_steps: Optional[int] = None
    forced: bool = False


@dataclass(frozen=True)
class TurnState:
    game: GameState
    dice_values: DiceValues
    dice_used: DiceUsed
    pending: Optional[PendingChoice]
    finished: bool
    events: Tuple[str, ...]
    bonus_queue: Tuple[int, ...] = ()
    broken_blockade: Optional[Tuple[str, str]] = None


def _turn_with(turn: TurnState, **changes) -> TurnState:
    get = changes.get
    return TurnState(
        get("game", turn.game),
        get("dice_values", turn.dice_values),
        get("dice_used", turn.dice_used),
        get("pending", turn.pending),
        get("finished", turn.finished),
        get("events", turn.events),
        get("bonus_queue", turn.bonus_queue),
        get("broken_blockade", turn.broken_blockade),
    )


def roll_dice(game: GameState, dice1: int, dice2: int) -> TurnState:
    """Empieza una tirada con dados ya conocidos (azar o introducidos a mano)."""
    if game.is_game_over:
        raise ValueError("La partida ya terminó")
    if dice1 not in DIE_FACES or dice2 not in DIE_FACES:
        raise ValueError("Cada dado debe valer entre 1 y 6")

    is_double = dice1 == dice2
    starts_streak = game.consecutive_doubles == 0
    game = evolve(
        game,
        consecutive_doubles=game.consecutive_doubles + 1 if is_double else 0,
        last_moved_piece_id=None if starts_streak else game.last_moved_piece_id,
    )
    turn = TurnState(
        game=game,
        dice_values=DiceValues(dice1, dice2),
        dice_used=DiceUsed(False, False),
        pending=None,
        finished=False,
        events=(),
    )
    if game.consecutive_doubles >= MAX_CONSECUTIVE_DOUBLES:
        return _punish_triple_double(turn)
    return _continue(_resolve_take_outs(turn))


def legal_actions(turn: TurnState) -> Tuple[Action, ...]:
    return turn.pending.actions if turn.pending is not None else ()


def action_steps(turn: TurnState, action: Action) -> int:
    """Cuántas casillas avanzaría la ficha con esa acción."""
    if turn.pending is None:
        raise ValueError("No hay ninguna decisión pendiente")
    if turn.pending.kind == "bonus":
        return turn.pending.bonus_steps
    return _die_value(turn.dice_values, action.die_num)


def play(turn: TurnState, action: Action) -> TurnState:
    """Aplica una acción de legal_actions(turn) y resuelve lo que siga."""
    if turn.pending is None:
        raise ValueError("No hay ninguna decisión pendiente")
    if action not in turn.pending.actions:
        raise ValueError(f"Jugada no válida: {action}")

    breaks_blockade = turn.pending.kind == "move" and turn.pending.forced
    steps = action_steps(turn, action)
    turn = _turn_with(turn, pending=None)
    move = _break_blockade if breaks_blockade else _apply_move
    return _continue(move(turn, action.piece_id, steps, action.die_num))


def rebuild_ban(turn: TurnState) -> Optional[Tuple[str, int]]:
    """(ficha que se quedó, casilla) si rompiste un bloqueo propio con dobles."""
    if turn.broken_blockade is None:
        return None
    leaver, partner = turn.broken_blockade
    position = _find_piece(turn.game, leaver).position
    return (partner, position) if isinstance(position, int) else None


def triple_double_victim(game: GameState) -> Optional[Piece]:
    """Ficha que vuelve a casa si quien tira ahora saca un tercer doble."""
    last = next((p for p in game.player_pieces(game.current_player) if p.id == game.last_moved_piece_id), None)
    return last if last is not None and _is_on_main_path(last) else None


def _continue(turn: TurnState) -> TurnState:
    if turn.pending is not None or turn.finished:
        return turn
    if turn.bonus_queue:
        steps, rest = turn.bonus_queue[0], turn.bonus_queue[1:]
        return _continue(_grant_bonus(_turn_with(turn, bonus_queue=rest), steps))
    return _resolve_next_decision(turn)


def _resolve_next_decision(turn: TurnState) -> TurnState:
    game = turn.game
    all_pieces = game.all_pieces()
    crowd = crowd_of(all_pieces)  # una vez por decisión: lo comparten las reglas y las opciones
    valid = calculate_valid_moves(
        pieces=game.player_pieces(game.current_player),
        dice_values=turn.dice_values,
        dice_used=turn.dice_used,
        all_pieces=all_pieces,
        banned=rebuild_ban(turn),
        crowd=crowd,
    )
    if valid.auto_action is not None:
        return _continue(_apply_auto_action(turn, valid.auto_action))

    actions = _move_actions(game, valid, crowd)
    if not actions:
        return _end_turn(turn)
    if len(actions) == 1:
        only = actions[0]
        move = _break_blockade if valid.forced_blockade else _apply_move
        steps = _die_value(turn.dice_values, only.die_num)
        return _continue(move(turn, only.piece_id, steps, only.die_num))

    return _turn_with(turn, pending=PendingChoice(kind="move", actions=actions, forced=valid.forced_blockade))


def _break_blockade(turn: TurnState, piece_id: str, steps: int, die_num: Optional[int]) -> TurnState:
    pieces = turn.game.player_pieces(turn.game.current_player)
    origin = next(p.position for p in pieces if p.id == piece_id)
    partner = next((p.id for p in pieces if p.id != piece_id and p.position == origin), None)
    moved = _apply_move(turn, piece_id, steps, die_num)
    return moved if partner is None else _turn_with(moved, broken_blockade=(piece_id, partner))


def _move_actions(game: GameState, valid: ValidMovesResult, crowd) -> Tuple[Action, ...]:
    """Una acción por (casilla de origen, valor del dado) que de verdad se puede jugar."""
    by_id = {p.id: p for p in game.player_pieces(game.current_player)}
    seen = set()
    actions: List[Action] = []
    for piece_id in valid.movable_ids:
        piece = by_id[piece_id]
        for die in valid.available_dies:
            key = (piece.position, die.val)
            if key not in seen and landing(piece, die.val, crowd) is not None:
                seen.add(key)
                actions.append(Action(piece_id, die.num))
    return tuple(actions)


def _apply_auto_action(turn: TurnState, auto: AutoAction) -> TurnState:
    if _find_piece(turn.game, auto.piece_id).position == "home":
        taken = _take_out_one(turn)
        if taken is None:
            raise RuntimeError("Las reglas pidieron sacar ficha pero la salida está bloqueada")
        return _mark_used(taken, auto.die.num)
    return _apply_move(turn, auto.piece_id, auto.die.val, auto.die.num)


def _apply_move(turn: TurnState, piece_id: str, steps: int, die_num: Optional[int]) -> TurnState:
    game = turn.game
    player = game.current_player
    result = move_piece_on_board(game.player_pieces(player), piece_id, steps, game.all_pieces())
    if not result.success:
        raise ValueError(f"{piece_id} no puede avanzar {steps} casillas")

    game = evolve(game.with_pieces(player, result.updated_pieces), last_moved_piece_id=piece_id)
    turn = _mark_used(_log(_turn_with(turn, game=game), f"MOVER:{piece_id}:{steps}"), die_num)

    if result.captured_id is not None:
        turn = _send_home(turn, result.captured_id, "CAPTURA")
        return _grant_bonus(turn, CAPTURE_BONUS_STEPS)

    if _is_at_meta(turn.game, piece_id):
        turn = _log(turn, f"META:{piece_id}")
        if check_win_condition(turn.game.player_pieces(player), player):
            return _turn_with(turn, game=evolve(turn.game, winner=player), pending=None, finished=True)
        return _grant_bonus(turn, META_BONUS_STEPS)

    return turn


def _grant_bonus(turn: TurnState, steps: int) -> TurnState:
    game = turn.game
    pieces = game.player_pieces(game.current_player)
    crowd = crowd_of(game.all_pieces())
    seen = set()
    eligible: List[Action] = []
    for piece in pieces:
        if piece.position not in seen and landing(piece, steps, crowd) is not None:
            seen.add(piece.position)
            eligible.append(Action(piece.id, None))

    if not eligible:
        return _log(turn, f"BONO_PERDIDO:{steps}")
    if len(eligible) == 1:
        return _apply_move(turn, eligible[0].piece_id, steps, die_num=None)
    return _turn_with(turn, pending=PendingChoice(kind="bonus", actions=tuple(eligible), bonus_steps=steps))


def _resolve_take_outs(turn: TurnState) -> TurnState:
    dice1, dice2 = turn.dice_values.dice1, turn.dice_values.dice2
    taken = 0
    for _ in range(_take_out_count(dice1, dice2)):
        next_turn = _take_out_one(turn)
        if next_turn is None:
            break
        turn, taken = next_turn, taken + 1

    if taken == 0:
        return turn
    if dice1 == FIVE and dice2 == FIVE:
        used = DiceUsed(True, taken >= 2)
    elif FIVE in (dice1, dice2):
        used = DiceUsed(dice1 == FIVE, dice2 == FIVE)
    else:
        used = DiceUsed(True, True)
    return _turn_with(turn, dice_used=used)


def _take_out_count(dice1: int, dice2: int) -> int:
    return ((dice1 == FIVE) + (dice2 == FIVE)) or int(dice1 + dice2 == FIVE)


def _take_out_one(turn: TurnState) -> Optional[TurnState]:
    game = turn.game
    player = game.current_player
    result = take_piece_out_of_home(game.player_pieces(player), player, game.all_pieces())
    if result.piece_id is None:
        return None

    game = evolve(game.with_pieces(player, result.updated_pieces), last_moved_piece_id=result.piece_id)
    turn = _log(_turn_with(turn, game=game), f"SACAR:{result.piece_id}")
    if result.captured_id is not None:
        turn = _send_home(turn, result.captured_id, "CAPTURA_SALIDA")
        turn = _turn_with(turn, bonus_queue=turn.bonus_queue + (CAPTURE_BONUS_STEPS,))
    return turn


def _punish_triple_double(turn: TurnState) -> TurnState:
    game = turn.game
    turn = _log(turn, "TRIPLE_DOBLE")
    victim = triple_double_victim(game)
    if victim is not None:
        turn = _send_home(turn, victim.id, "CASTIGO")
    game = evolve(turn.game, current_player=game.opponent(game.current_player), consecutive_doubles=0)
    return _turn_with(turn, game=game, pending=None, finished=True)


def _end_turn(turn: TurnState) -> TurnState:
    game = turn.game
    if turn.dice_values.dice1 != turn.dice_values.dice2:
        game = evolve(game, current_player=game.opponent(game.current_player), consecutive_doubles=0)
    return _turn_with(turn, game=game, pending=None, finished=True)


def _die_value(values: DiceValues, die_num: int) -> int:
    return values.dice1 if die_num == 1 else values.dice2


def _mark_used(turn: TurnState, die_num: Optional[int]) -> TurnState:
    if die_num is None:
        return turn
    used = turn.dice_used
    used = DiceUsed(True, used.dice2) if die_num == 1 else DiceUsed(used.dice1, True)
    return _turn_with(turn, dice_used=used)


def _log(turn: TurnState, event: str) -> TurnState:
    return _turn_with(turn, events=turn.events + (event,))


def _send_home(turn: TurnState, piece_id: str, event: str) -> TurnState:
    owner = get_player_from_piece_id(piece_id)
    pieces = capture_piece_to_home(turn.game.player_pieces(owner), piece_id)
    return _log(_turn_with(turn, game=turn.game.with_pieces(owner, pieces)), f"{event}:{piece_id}")


def _find_piece(game: GameState, piece_id: str) -> Piece:
    return next(p for p in game.all_pieces() if p.id == piece_id)


def _is_at_meta(game: GameState, piece_id: str) -> bool:
    prefix = get_prefix_from_player(get_player_from_piece_id(piece_id))
    return _find_piece(game, piece_id).position == f"{prefix}{HOME_RUN_LENGTH}"


def _is_on_main_path(piece: Piece) -> bool:
    return isinstance(piece.position, int)