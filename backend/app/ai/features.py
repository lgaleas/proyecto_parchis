# backend/app/ai/features.py
"""
Convierte una posición en el vector que evalúa la red, SIEMPRE desde la
perspectiva de un jugador ("mis fichas" vs "las del rival").

La red solo valora posiciones con la TIRADA TERMINADA. La lógica de búsqueda
de capturas y amenazas vive en ai/amenazas.py; aquí se ensamblan las
posiciones relativas y los rasgos tácticos para la red neuronal.

FEATURE_VERSION identifica el SIGNIFICADO de los rasgos: súbelo cada vez
que cambie cómo se calcula alguno, aunque no cambie FEATURE_SIZE.
"""

from collections import Counter
from typing import Dict, List, Optional, Set, Tuple

from ..engine.constants import (
    HOME_RUN_LENGTH,
    MAIN_PATH_LENGTH,
    PIECES_PER_PLAYER,
    PLAYERS,
    START_POSITIONS,
)
from ..engine.engine import (
    DIE_FACES,
    FIVE,
    MAX_CONSECUTIVE_DOUBLES,
    TurnState,
    triple_double_victim,
)
from ..engine.rules import get_blockade_positions
from ..engine.state import GameState, Position
from .amenazas import (
    CELL_CAPACITY,
    DICE_OUTCOMES,
    DIRECT_REACH,
    FAR_REACH,
    LAST_STEP,
    META_SLOT,
    OWN_PATH_CELLS,
    OWN_SLOTS,
    Reach,
    Threat,
    absolute_cell,
    board_crowd,
    board_walls,
    capture_reach,
    capture_risk,
    exposed,
    hit_distance,
    own_slot,
    relative_cell,
    threats,
)

__all__ = [
    "CELL_CAPACITY", "DICE_OUTCOMES", "DIRECT_REACH", "FAR_REACH", "FEATURE_SIZE", "FEATURE_VERSION",
    "LAST_STEP", "MAX_PROGRESS", "META_SLOT", "OWN_PATH_CELLS", "OWN_SLOTS", "Reach", "Threat",
    "capture_reach", "capture_risk", "encode_all", "exposed", "hit_distance", "mobility",
    "own_slot", "progress", "threats", "triple_double_stake",
]

FEATURE_VERSION = 6

OPPONENT_SLOTS = 1 + MAIN_PATH_LENGTH + HOME_RUN_LENGTH
GLOBAL_FEATURES = 2
SIDE_FEATURES = 15
FEATURE_SIZE = OWN_SLOTS + OPPONENT_SLOTS + GLOBAL_FEATURES + 2 * SIDE_FEATURES  # 182
MAX_PROGRESS = PIECES_PER_PLAYER * META_SLOT

BLOCK_REACH = 6
WALL_LOOKAHEAD = 12


def _finish_probability(steps: int) -> float:
    return sum(w for a, b, w in DICE_OUTCOMES if steps in (a, b, a + b)) / 36


FINISH_PROBABILITY = {steps: _finish_probability(steps) for steps in range(1, HOME_RUN_LENGTH)}


def _opponent_slot(position: Position, perspective: str) -> int:
    if position == "home":
        return 0
    if isinstance(position, int):
        return 1 + relative_cell(position, perspective)
    return MAIN_PATH_LENGTH + int(position[1:])


def progress(game: GameState, player: str) -> int:
    """Avance total de las fichas de un jugador."""
    return sum(own_slot(p.position, player) for p in game.player_pieces(player))


def _slots(game: GameState, player: str) -> List[int]:
    return [own_slot(p.position, player) for p in game.player_pieces(player) if p.position != "home"]


def _global_features(game: GameState, perspective: str) -> List[float]:
    return [
        float(game.current_player == perspective),
        game.consecutive_doubles / MAX_CONSECUTIVE_DOUBLES,
    ]


def _board_vector(game: GameState, perspective: str) -> List[float]:
    unit = 1.0 / PIECES_PER_PLAYER
    own = [0.0] * OWN_SLOTS
    for piece in game.player_pieces(perspective):
        own[own_slot(piece.position, perspective)] += unit
    rival = [0.0] * OPPONENT_SLOTS
    for piece in game.player_pieces(game.opponent(perspective)):
        rival[_opponent_slot(piece.position, perspective)] += unit
    return own + rival + _global_features(game, perspective)


def _held_back(game: GameState, player: str, walls: Set[int]) -> int:
    """Fichas rivales con un bloqueo tuyo a <= 6 casillas."""
    if not walls:
        return 0
    rival = game.opponent(player)
    held = 0
    for piece in game.player_pieces(rival):
        if isinstance(piece.position, int):
            start = relative_cell(piece.position, rival)
            ahead = range(start + 1, min(start + BLOCK_REACH, LAST_STEP) + 1)
            held += any(absolute_cell(step, rival) in walls for step in ahead)
    return held


def triple_double_stake(game: GameState, player: str) -> float:
    """Avance (0..1) de la ficha que `player` perdería si su próxima tirada es el tercer doble."""
    if game.current_player != player or game.consecutive_doubles != MAX_CONSECUTIVE_DOUBLES - 1:
        return 0.0
    victim = triple_double_victim(game)
    return 0.0 if victim is None else own_slot(victim.position, player) / OWN_PATH_CELLS


def _exit_room(game: GameState, player: str) -> int:
    pieces = game.player_pieces(player)
    in_home = sum(p.position == "home" for p in pieces)
    own_at_exit = sum(p.position == START_POSITIONS[player] for p in pieces)
    return max(0, min(in_home, CELL_CAPACITY - own_at_exit))


def _can_advance(slot: int, steps: int, player: str, walls: Set[int]) -> bool:
    target = slot + steps
    if target > META_SLOT:
        return False
    if not walls:
        return True
    crossed = range(slot + 1, min(target, OWN_PATH_CELLS) + 1)
    return not any(absolute_cell(s - 1, player) in walls for s in crossed)


def _wasted_dice(d1: int, d2: int, usable: Set[int], after_exit: Set[int], can_exit: bool) -> int:
    if can_exit and d1 + d2 == FIVE:
        return 0
    if can_exit and FIVE in (d1, d2):
        return sum(d != FIVE and d not in after_exit for d in (d1, d2))
    return (d1 not in usable) + (d2 not in usable)


def mobility(game: GameState, player: str, walls: Optional[Set[int]] = None) -> Tuple[float, float]:
    """(fracción de dados que se esperan perder en la próxima tirada, P(no usar ninguno))."""
    walls = board_walls(board_crowd(game)) if walls is None else walls
    slots = _slots(game, player)
    usable = {v for v in DIE_FACES if any(_can_advance(s, v, player, walls) for s in slots)}
    after_exit = usable | {v for v in DIE_FACES if _can_advance(1, v, player, walls)}
    can_exit = _exit_room(game, player) > 0

    wasted_total = stuck = 0
    for d1, d2, weight in DICE_OUTCOMES:
        wasted = _wasted_dice(d1, d2, usable, after_exit, can_exit)
        wasted_total += weight * wasted
        stuck += weight * (wasted == 2)
    return wasted_total / 72, stuck / 36


def _wall_ahead(slot: int, player: str, walls: Set[int]) -> bool:
    if not walls:
        return False
    last = min(slot + WALL_LOOKAHEAD, OWN_PATH_CELLS)
    return any(absolute_cell(s - 1, player) in walls for s in range(slot + 1, last + 1))


def _side_features(game: GameState, player: str, crowd: Counter, walls: Set[int]) -> List[float]:
    danger = threats(game, player, crowd, walls, odds=game.current_player != player)
    own_walls = set(get_blockade_positions(game.player_pieces(player)))
    slots = _slots(game, player)
    board = [s for s in slots if s <= OWN_PATH_CELLS]
    lane = [META_SLOT - s for s in slots if OWN_PATH_CELLS < s < META_SLOT]
    wasted, stuck = mobility(game, player, walls)
    unit = 1.0 / PIECES_PER_PLAYER
    return [
        sum(t.probability for t in danger) * unit,
        max((t.probability for t in danger), default=0.0),
        sum(t.probability * t.slot for t in danger) / OWN_PATH_CELLS * unit,
        sum(t.far for t in danger) * unit,
        len(own_walls) / 2,
        _held_back(game, player, own_walls) * unit,
        progress(game, player) / MAX_PROGRESS,
        wasted,
        stuck,
        len(lane) * unit,
        sum(1 - FINISH_PROBABILITY[k] for k in lane) * unit,
        (OWN_PATH_CELLS - min(board)) / OWN_PATH_CELLS if board else 0.0,
        (max(board) - min(board)) / OWN_PATH_CELLS if board else 0.0,
        sum(_wall_ahead(s, player, walls) for s in board) * unit,
        triple_double_stake(game, player),
    ]


def encode_all(turn: TurnState) -> Dict[str, List[float]]:
    """El vector de la posición desde la perspectiva de CADA jugador."""
    game = turn.game
    crowd = board_crowd(game)
    walls = board_walls(crowd)
    sides = {player: _side_features(game, player, crowd, walls) for player in PLAYERS}
    return {
        player: _board_vector(game, player) + sides[player] + sides[game.opponent(player)]
        for player in PLAYERS
    }