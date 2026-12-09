# backend/app/ai/amenazas.py
"""
Cálculo exacto de amenazas y probabilidades de captura en la próxima tirada.
Extraído de features.py para aislar el motor de poda combinatoria de la
codificación vectorial de la red neuronal.

- `threats` y `capture_risk`: calculan la probabilidad exacta (sobre las 36
  combinaciones de dados) de que el rival coma cada ficha expuesta en su
  próxima tirada, jugando la tirada entera con el motor.
- `Reach` y `capture_reach`: cota exacta de alcance sin bloqueos para podar
  tiradas y estados intermedios que jamás podrían producir una captura.

Poda de jugadas (_action_possible): una jugada que cae en la casilla de
cualquier ficha expuesta (aunque ya se haya visto comida en otra rama)
cobra el bono de captura, y ese bono puede llevar a otra ficha. La cota lo
cuenta: podar de menos solo cuesta explorar algo más; podar de más perdería
capturas encadenadas.
"""

from collections import Counter
from dataclasses import dataclass, replace
from itertools import combinations
from typing import Dict, FrozenSet, Iterable, List, Optional, Set, Tuple

from ..engine.constants import (
    HOME_RUN_LENGTH,
    MAIN_PATH_LENGTH,
    PLAYERS,
    SAFE_CELLS,
    START_POSITIONS,
    path_cells,
)
from ..engine.engine import (
    CAPTURE_BONUS_STEPS,
    FIVE,
    META_BONUS_STEPS,
    Action,
    TurnState,
    action_steps,
    legal_actions,
    play,
    roll_dice,
)
from ..engine.rules import BLOCKADE_SIZE
from ..engine.state import GameState, Position

DICE_OUTCOMES = tuple((a, b, 1 if a == b else 2) for a in range(1, 7) for b in range(a, 7))
CELL_CAPACITY = BLOCKADE_SIZE
OWN_PATH_CELLS = path_cells(PLAYERS[0])
LAST_STEP = OWN_PATH_CELLS - 1
OWN_SLOTS = 1 + OWN_PATH_CELLS + HOME_RUN_LENGTH
META_SLOT = OWN_SLOTS - 1

DIRECT_REACH = 12
FAR_REACH = 24


def relative_cell(cell: int, player: str) -> int:
    return (cell - START_POSITIONS[player]) % MAIN_PATH_LENGTH


def absolute_cell(relative: int, player: str) -> int:
    return (START_POSITIONS[player] - 1 + relative) % MAIN_PATH_LENGTH + 1


def own_slot(position: Position, player: str) -> int:
    """0 = nido, 1..64 = recorrido desde la salida, 65..72 = pasillo (72 = meta)."""
    if position == "home":
        return 0
    if isinstance(position, int):
        return 1 + relative_cell(position, player)
    return OWN_PATH_CELLS + int(position[1:])


def board_crowd(game: GameState) -> Counter:
    return Counter(p.position for p in game.all_pieces() if isinstance(p.position, int))


def board_walls(crowd: Counter) -> Set[int]:
    return {cell for cell, count in crowd.items() if count >= CELL_CAPACITY}


def hit_distance(attacker_cell: int, attacker: str, target_cell: int, walls: Set[int]) -> Optional[int]:
    """
    Pasos que le faltan a una ficha de `attacker` para caer en target_cell.
    None si no pasa por ahí o si un bloqueo le corta el paso.
    """
    start = relative_cell(attacker_cell, attacker)
    target = relative_cell(target_cell, attacker)
    if not start < target <= LAST_STEP:
        return None
    if walls and any(absolute_cell(step, attacker) in walls for step in range(start + 1, target)):
        return None
    return target - start


def exposed(game: GameState, player: str, crowd: Optional[Counter] = None) -> Dict[str, int]:
    """
    Fichas de `player` que el rival podría llegar a comer (id -> casilla):
    en el camino, fuera de seguros y de bloqueos (salvo en la salida rival).
    """
    crowd = board_crowd(game) if crowd is None else crowd
    rival_exit = START_POSITIONS[game.opponent(player)]
    found: Dict[str, int] = {}
    for piece in game.player_pieces(player):
        cell = piece.position
        if isinstance(cell, int) and (cell == rival_exit or (cell not in SAFE_CELLS and crowd[cell] < CELL_CAPACITY)):
            found[piece.id] = cell
    return found


@dataclass(frozen=True)
class Reach:
    """Cota exacta de captura sin bloqueos."""
    distances: FrozenSet[int]
    meta: FrozenSet[int]
    exit_hit: bool

    def within(self, steps: int) -> bool:
        return self.exit_hit or any(d <= steps for d in self.distances | self.meta)

    def roll(self, d1: int, d2: int) -> bool:
        reach = {d1, d2, d1 + d2}
        takes_out = FIVE in (d1, d2) or d1 + d2 == FIVE
        return bool(reach & self.distances or reach & self.meta) or (self.exit_hit and takes_out)


def capture_reach(game: GameState, player: str, cells: Iterable[int]) -> Reach:
    """Cota de captura del rival sobre las casillas `cells` de `player`."""
    cells = tuple(cells)
    rival = game.opponent(player)
    pieces = game.player_pieces(rival)
    rival_exit = START_POSITIONS[rival]
    at_home = any(p.position == "home" for p in pieces)
    origins = [p.position for p in pieces if isinstance(p.position, int)] + ([rival_exit] if at_home else [])
    distances = frozenset(
        d
        for origin in origins
        for cell in cells
        if cell != rival_exit
        for d in (hit_distance(origin, rival, cell, set()),)
        if d is not None
    )
    meta = frozenset(META_SLOT - own_slot(p.position, rival) for p in pieces if p.position != "home") - {0}
    return Reach(distances, meta, at_home and rival_exit in cells)


def _possible(roller: str, slots: List[int], steps: List[int], five_left: bool, targets: Dict[str, int]) -> bool:
    if not targets or not steps:
        return False
    sums = {sum(c) for k in range(1, len(steps) + 1) for c in combinations(steps, k)}
    at_home = 0 in slots
    exit_cell = START_POSITIONS[roller]
    if at_home and five_left and exit_cell in targets.values():
        return True
    if any(0 < slot < META_SLOT and META_SLOT - slot in sums for slot in slots):
        return True
    origins = [slot - 1 for slot in slots if 1 <= slot <= OWN_PATH_CELLS] + ([0] if at_home else [])
    for cell in targets.values():
        if cell != exit_cell:
            target = relative_cell(cell, roller)
            if target <= LAST_STEP and any(0 < target - origin and target - origin in sums for origin in origins):
                return True
    return False


def _unused_dice(turn: TurnState) -> List[Tuple[int, int]]:
    values = (turn.dice_values.dice1, turn.dice_values.dice2)
    used = (turn.dice_used.dice1, turn.dice_used.dice2)
    return [(n + 1, value) for n, (value, done) in enumerate(zip(values, used)) if not done]


def _state_possible(turn: TurnState, targets: Dict[str, int]) -> bool:
    roller = turn.game.current_player
    dice = [value for _, value in _unused_dice(turn)]
    steps = dice + list(turn.bonus_queue)
    if turn.pending is not None and turn.pending.kind == "bonus":
        steps.append(turn.pending.bonus_steps)
    slots = [own_slot(p.position, roller) for p in turn.game.player_pieces(roller)]
    return _possible(roller, slots, steps, FIVE in dice, targets)


def _action_possible(turn: TurnState, action: Action, left: Dict[str, int], targets: Dict[str, int]) -> bool:
    """
    ¿Puede esta jugada acabar comiendo alguna ficha de `left` (las que aún
    no se vieron comidas)? Caer en la casilla de cualquiera de `targets`
    cobra el bono de captura, que puede llevar a otra.
    """
    roller = turn.game.current_player
    moved = action_steps(turn, action)
    dice = [value for num, value in _unused_dice(turn) if num != action.die_num]
    slots = []
    landed = 0
    for piece in turn.game.player_pieces(roller):
        slot = own_slot(piece.position, roller)
        if piece.id == action.piece_id:
            slot += moved
            landed = slot
        slots.append(slot)
    cell = absolute_cell(landed - 1, roller) if landed <= OWN_PATH_CELLS else None
    if cell is not None and cell in left.values():
        return True
    steps = dice + list(turn.bonus_queue)
    if landed == META_SLOT:
        steps.append(META_BONUS_STEPS)
    elif cell is not None and cell in targets.values():
        steps.append(CAPTURE_BONUS_STEPS)
    return _possible(roller, slots, steps, FIVE in dice, left)


def _roll_captures(game: GameState, d1: int, d2: int, targets: Dict[str, int]) -> Set[str]:
    hits: Set[str] = set()
    seen = set()
    stack = [roll_dice(game, d1, d2)]
    while stack and len(hits) < len(targets):
        turn = stack.pop()
        hits.update(p.id for p in turn.game.all_pieces() if p.id in targets and p.position == "home")
        pending = turn.pending
        if pending is None:
            continue
        left = {pid: cell for pid, cell in targets.items() if pid not in hits}
        if not _state_possible(turn, left):
            continue
        key = (
            tuple(p.position for p in turn.game.all_pieces()),
            turn.dice_used,
            turn.bonus_queue,
            pending.kind,
            pending.bonus_steps,
            pending.forced,
            turn.broken_blockade,
        )
        if key in seen:
            continue
        seen.add(key)
        stack.extend(
            play(turn, action) for action in legal_actions(turn) if _action_possible(turn, action, left, targets)
        )
    return hits


@dataclass(frozen=True)
class Threat:
    piece_id: str
    slot: int
    probability: float
    far: bool


def threats(
    game: GameState,
    player: str,
    crowd: Optional[Counter] = None,
    walls: Optional[Set[int]] = None,
    odds: bool = True,
) -> List[Threat]:
    """Fichas expuestas de `player` y la P exacta de que el rival pueda comerlas en su próxima tirada."""
    crowd = board_crowd(game) if crowd is None else crowd
    walls = board_walls(crowd) if walls is None else walls
    targets = exposed(game, player, crowd)
    if not targets:
        return []
    rival = game.opponent(player)

    hits: Counter = Counter()
    if odds and not game.is_game_over:
        reach = capture_reach(game, player, targets.values())
        rolling = game if game.current_player == rival else replace(
            game, current_player=rival, consecutive_doubles=0, last_moved_piece_id=None,
        )
        for d1, d2, weight in DICE_OUTCOMES:
            if reach.roll(d1, d2):
                for piece_id in _roll_captures(rolling, d1, d2, targets):
                    hits[piece_id] += weight

    rival_exit = START_POSITIONS[rival]
    sources = [p.position for p in game.player_pieces(rival) if isinstance(p.position, int)]
    result = []
    for piece_id, cell in targets.items():
        far = cell != rival_exit and any(
            (d := hit_distance(source, rival, cell, walls)) is not None and DIRECT_REACH < d <= FAR_REACH
            for source in sources
        )
        result.append(Threat(piece_id, own_slot(cell, player), hits[piece_id] / 36, far))
    return result


def capture_risk(game: GameState, player: str) -> Dict[str, float]:
    """P(que el rival pueda comer cada ficha de `player` en su próxima tirada), exacta; 0 si está a salvo."""
    risk = {p.id: 0.0 for p in game.player_pieces(player)}
    risk.update({t.piece_id: t.probability for t in threats(game, player)})
    return risk