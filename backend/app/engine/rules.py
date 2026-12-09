# backend/app/engine/rules.py
"""
Motor de reglas puro del Parchís operando sobre las estructuras inmutables de state.py.

Dobles y bloqueos:
- Con un doble, si alguna ficha tuya que puede moverse está en un bloqueo
  (propio o mixto), el PRIMER dado tiene que moverla.
- Con el SEGUNDO dado mueves la ficha que quieras salvo la jugada que rehace el
  MISMO bloqueo (`banned`, calculado por engine.rebuild_ban), a menos que
  rehacerlo sea la única jugada legal disponible.

Rendimiento: "¿puede avanzar esta ficha?" se pregunta millones de veces (sobre
todo al calcular amenazas, ai/amenazas.py). `landing` responde sin construir
listas ni objetos; move_piece_on_board la usa por dentro, así que las reglas de
avance están escritas en un único sitio.
"""

from collections import Counter
from dataclasses import dataclass, replace
from typing import Dict, Iterable, List, Optional, Tuple

from .constants import (
    HOME_ENTRIES,
    HOME_RUN_LENGTH,
    MAIN_PATH_LENGTH,
    PIECES_PER_PLAYER,
    PLAYER_PREFIX,
    PREFIX_PLAYER,
    SAFE_CELLS,
    START_POSITIONS,
)
from .state import Piece, Position

BLOCKADE_SIZE = 2
Ban = Tuple[str, int]


def get_player_from_piece_id(piece_id: str) -> str:
    return PREFIX_PLAYER[piece_id[0]]


def get_prefix_from_player(player: str) -> str:
    return PLAYER_PREFIX[player]


def crowd_of(all_pieces: Iterable[Piece]) -> Counter:
    """Fichas por casilla del camino principal (de cualquier color)."""
    return Counter(p.position for p in all_pieces if isinstance(p.position, int))


def _track(player: str) -> Tuple[Position, ...]:
    """Casillas que pisa `player` en orden: de su salida a su entrada al pasillo, y hasta la meta."""
    cells: List[Position] = []
    cell = START_POSITIONS[player]
    while True:
        cells.append(cell)
        if cell == HOME_ENTRIES[player]:
            break
        cell = 1 if cell == MAIN_PATH_LENGTH else cell + 1
    prefix = PLAYER_PREFIX[player]
    return tuple(cells) + tuple(f"{prefix}{step}" for step in range(1, HOME_RUN_LENGTH + 1))


TRACKS: Dict[str, Tuple[Position, ...]] = {player: _track(player) for player in PREFIX_PLAYER.values()}
TRACK_INDEX: Dict[str, Dict[Position, int]] = {
    player: {position: i for i, position in enumerate(track)} for player, track in TRACKS.items()
}


@dataclass(frozen=True)
class MoveResult:
    success: bool
    updated_pieces: List[Piece]
    path: List[Position]
    captured_id: Optional[str] = None


@dataclass(frozen=True)
class TakeOutResult:
    updated_pieces: List[Piece]
    piece_id: Optional[str]
    captured_id: Optional[str] = None


@dataclass(frozen=True)
class Die:
    num: int
    val: int


@dataclass(frozen=True)
class AutoAction:
    piece_id: str
    die: Die


@dataclass(frozen=True)
class DiceValues:
    dice1: int
    dice2: int


@dataclass(frozen=True)
class DiceUsed:
    dice1: bool
    dice2: bool


@dataclass(frozen=True)
class ValidMovesResult:
    movable_ids: List[str]
    forced_blockade: bool
    auto_action: Optional[AutoAction]
    available_dies: List[Die]


def get_free_home_slot(pieces: List[Piece], exclude_id: Optional[str] = None) -> int:
    taken = {p.home_slot for p in pieces if p.position == "home" and p.id != exclude_id}
    for slot in range(PIECES_PER_PLAYER):
        if slot not in taken:
            return slot
    return 0


def capture_piece_to_home(pieces: List[Piece], piece_id: str) -> List[Piece]:
    free_slot = get_free_home_slot(pieces, exclude_id=piece_id)
    return [replace(p, position="home", home_slot=free_slot) if p.id == piece_id else p for p in pieces]


def take_piece_out_of_home(
    pieces: List[Piece],
    player: str,
    all_pieces: Optional[List[Piece]] = None,
) -> TakeOutResult:
    """Saca una ficha a la casilla de salida, comiendo rival solo si la salida ya tiene 2 fichas."""
    if all_pieces is None:
        all_pieces = pieces

    piece_in_home = next((p for p in pieces if p.position == "home"), None)
    if piece_in_home is None:
        return TakeOutResult(updated_pieces=pieces, piece_id=None)

    start_position = START_POSITIONS[player]
    prefix = get_prefix_from_player(player)

    pieces_at_start = [p for p in all_pieces if p.position == start_position]
    my_pieces_at_start = [p for p in pieces_at_start if p.id.startswith(prefix)]
    opponent_pieces_at_start = [p for p in pieces_at_start if not p.id.startswith(prefix)]

    if len(my_pieces_at_start) >= BLOCKADE_SIZE:
        return TakeOutResult(updated_pieces=pieces, piece_id=None)

    captured_id = (
        opponent_pieces_at_start[0].id
        if opponent_pieces_at_start and len(pieces_at_start) >= BLOCKADE_SIZE
        else None
    )
    updated_pieces = [Piece(p.id, start_position, None) if p.id == piece_in_home.id else p for p in pieces]
    return TakeOutResult(updated_pieces=updated_pieces, piece_id=piece_in_home.id, captured_id=captured_id)


def is_blockade(position: Position, all_pieces: List[Piece]) -> bool:
    """Bloqueo: 2 fichas en la misma casilla numérica, del mismo color o mixto."""
    if not isinstance(position, int):
        return False
    return sum(1 for p in all_pieces if p.position == position) >= BLOCKADE_SIZE


def landing(piece: Piece, steps: int, crowd: Counter) -> Optional[Position]:
    """
    Casilla en la que caería `piece` al avanzar `steps` por el recorrido de su
    color, o None si no puede: está en casa, se pasa de la meta (en el pasillo
    hace falta tiro exacto) o atraviesa o cae en un bloqueo. `crowd` = fichas
    por casilla (crowd_of). Son las reglas de avance de move_piece_on_board,
    sin construir nada.
    """
    if piece.position == "home" or steps < 1:
        return None
    player = PREFIX_PLAYER[piece.id[0]]
    start = TRACK_INDEX[player].get(piece.position)
    if start is None:
        return None
    track = TRACKS[player]
    end = start + steps
    if end >= len(track):
        return None
    count = crowd.get
    for i in range(start + 1, end):
        cell = track[i]
        if type(cell) is int and count(cell, 0) >= BLOCKADE_SIZE:
            return None
    target = track[end]
    if type(target) is int and count(target, 0) >= BLOCKADE_SIZE:
        return None
    return target


def move_piece_on_board(
    pieces: List[Piece],
    piece_id: str,
    steps: int,
    all_pieces: List[Piece],
    crowd: Optional[Counter] = None,
) -> MoveResult:
    """
    Mueve `piece_id` `steps` casillas por el recorrido precalculado de su color.
    Nadie atraviesa ni cae en un bloqueo y en el pasillo hace falta tiro exacto.
    """
    piece = next((p for p in pieces if p.id == piece_id), None)
    if piece is None:
        return MoveResult(success=False, updated_pieces=pieces, path=[])
    if crowd is None:
        crowd = crowd_of(all_pieces)
    target_cell = landing(piece, steps, crowd)
    if target_cell is None:
        return MoveResult(success=False, updated_pieces=pieces, path=[])

    player = PREFIX_PLAYER[piece_id[0]]
    start = TRACK_INDEX[player][piece.position]
    end = start + steps
    captured_id: Optional[str] = None
    if type(target_cell) is int and crowd.get(target_cell, 0) == 1 and target_cell not in SAFE_CELLS:
        target = next(p for p in all_pieces if p.position == target_cell)
        if target.id[0] != piece_id[0]:
            captured_id = target.id

    updated_pieces = [Piece(p.id, target_cell, p.home_slot) if p.id == piece_id else p for p in pieces]
    return MoveResult(
        success=True,
        updated_pieces=updated_pieces,
        path=list(TRACKS[player][start + 1 : end + 1]),
        captured_id=captured_id,
    )


def get_movable_pieces(pieces: List[Piece]) -> List[Piece]:
    return [p for p in pieces if p.position != "home"]


def check_win_condition(pieces: List[Piece], player: str) -> bool:
    target = f"{get_prefix_from_player(player)}{HOME_RUN_LENGTH}"
    return all(p.position == target for p in pieces)


def get_blockade_positions(pieces: List[Piece]) -> List[int]:
    counts: Dict[int, int] = {}
    for p in pieces:
        if isinstance(p.position, int):
            counts[p.position] = counts.get(p.position, 0) + 1
    return [pos for pos, count in counts.items() if count >= BLOCKADE_SIZE]


def calculate_valid_moves(
    pieces: List[Piece],
    dice_values: DiceValues,
    dice_used: DiceUsed,
    all_pieces: List[Piece],
    banned: Optional[Ban] = None,
    crowd: Optional[Counter] = None,
) -> ValidMovesResult:
    """`crowd` (opcional) = crowd_of(all_pieces) ya calculado por quien llama."""
    available_dies: List[Die] = []
    if not dice_used.dice1 and dice_values.dice1 > 0:
        available_dies.append(Die(num=1, val=dice_values.dice1))
    if not dice_used.dice2 and dice_values.dice2 > 0:
        available_dies.append(Die(num=2, val=dice_values.dice2))

    if not available_dies:
        return ValidMovesResult(movable_ids=[], forced_blockade=False, auto_action=None, available_dies=[])

    die5 = next((d for d in available_dies if d.val == 5), None)
    if die5 is not None and any(p.position == "home" for p in pieces):
        player = get_player_from_piece_id(pieces[0].id)
        exit_result = take_piece_out_of_home(pieces, player, all_pieces)
        if exit_result.piece_id:
            return ValidMovesResult(
                movable_ids=[exit_result.piece_id],
                forced_blockade=False,
                auto_action=AutoAction(piece_id=exit_result.piece_id, die=die5),
                available_dies=available_dies,
            )

    if crowd is None:
        crowd = crowd_of(all_pieces)

    def dice_each_can_use(candidates: Iterable[Piece], ban: Optional[Ban]) -> Dict[str, List[int]]:
        usable: Dict[str, List[int]] = {}
        for piece in candidates:
            indices = [
                idx
                for idx, die in enumerate(available_dies)
                if (target := landing(piece, die.val, crowd)) is not None and (piece.id, target) != ban
            ]
            if indices:
                usable[piece.id] = indices
        return usable

    on_board = get_movable_pieces(pieces)
    valid_moves_map = dice_each_can_use(on_board, banned)
    if not valid_moves_map and banned is not None:
        valid_moves_map = dice_each_can_use(on_board, None)

    movable_pieces = [p for p in on_board if p.id in valid_moves_map]
    is_double = dice_values.dice1 == dice_values.dice2
    both_dice_free = not dice_used.dice1 and not dice_used.dice2

    if is_double and both_dice_free:
        blockade_pieces = [
            p for p in movable_pieces if isinstance(p.position, int) and crowd[p.position] >= BLOCKADE_SIZE
        ]
        if blockade_pieces:
            return ValidMovesResult(
                movable_ids=[p.id for p in blockade_pieces],
                forced_blockade=True,
                auto_action=None,
                available_dies=available_dies,
            )

    if len(movable_pieces) == 1:
        piece = movable_pieces[0]
        valid_indices = valid_moves_map.get(piece.id, [])
        if len(valid_indices) == 1:
            return ValidMovesResult(
                movable_ids=[piece.id],
                forced_blockade=False,
                auto_action=AutoAction(piece_id=piece.id, die=available_dies[valid_indices[0]]),
                available_dies=available_dies,
            )

    return ValidMovesResult(
        movable_ids=[p.id for p in movable_pieces],
        forced_blockade=False,
        auto_action=None,
        available_dies=available_dies,
    )