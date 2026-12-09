# backend/app/ai/jugadas.py
"""
Las formas de jugar lo que queda de una tirada, sin red: solo motor.

- roll_lines: una línea por cada ORDEN de jugadas (continue_from necesita el
  estado exacto en el que estás).
- roll_paths / roll_ends: cada posición final distinta, recorriendo los estados
  intermedios con tabla de transposición (cada estado se expande una vez
  aunque se llegue por varios órdenes). Es lo que usa la profundidad 0.
- position_key identifica la posición al terminar la tirada y determina por
  completo lo que ve la red (features.encode_all).
- RollAnalysis: las líneas ya valoradas, de mejor a peor.
"""

from dataclasses import dataclass, replace
from typing import Dict, Hashable, List, Optional, Sequence, Tuple

from ..engine.constants import PLAYERS
from ..engine.engine import (
    MAX_CONSECUTIVE_DOUBLES,
    Action,
    TurnState,
    legal_actions,
    play,
    rebuild_ban,
    triple_double_victim,
)
from ..engine.state import GameState
from .rotadas import Gems

Step = Tuple[TurnState, Action]  # (estado justo antes de jugar, jugada)

__all__ = [
    "Line", "RankedAction", "RollAnalysis", "Step", "position_key", "roll_ends", "roll_lines", "roll_paths",
]


@dataclass(frozen=True)
class RankedAction:
    action: Action
    win_probability: float  # para el jugador que decide
    rough: bool = False     # valorada a menos profundidad que las mejores (solo con profundidad 2)


@dataclass(frozen=True)
class Line:
    """Una forma completa de jugar la tirada: las jugadas en orden y cómo queda."""
    steps: Tuple[Step, ...]
    end: TurnState
    key: Hashable = None  # position_key(end): las líneas que acaban igual comparten clave
    value: float = 0.0    # P(ganar) de quien decide al terminar la tirada
    deep: bool = False    # True si se valoró a dos tiradas


def roll_lines(turn: TurnState) -> List[Line]:
    """
    Todas las maneras de terminar la tirada desde `turn`, una por cada orden
    de jugadas. Se necesitan los órdenes concretos (continue_from reconoce
    el estado exacto en el que estás); para saber solo cómo puede acabar la
    tirada, usa roll_paths o roll_ends, que son mucho más rápidas.
    """
    lines: List[Line] = []

    def walk(current: TurnState, steps: Tuple[Step, ...]) -> None:
        if current.pending is None:
            lines.append(Line(steps, current))
            return
        for action in legal_actions(current):
            walk(play(current, action), steps + ((current, action),))

    walk(turn, ())
    return lines


def _layout(game: GameState) -> Tuple[Tuple[str, ...], ...]:
    """Casillas de cada color; las fichas del mismo color son intercambiables."""
    return tuple(tuple(sorted(str(p.position) for p in game.player_pieces(player))) for player in PLAYERS)


def position_key(turn: TurnState) -> Hashable:
    """
    Identifica la posición al terminar la tirada. Las fichas del mismo color
    son intercambiables. La última ficha movida solo importa si la próxima
    tirada podría ser el tercer doble: entonces cuenta la casilla de la
    ficha que se castigaría (ver engine.triple_double_victim). En cualquier
    otro caso, el orden en que se jugó la tirada no distingue posiciones.
    Determina por completo lo que ve la red (features.encode_all).
    """
    game = turn.game
    victim = triple_double_victim(game) if game.consecutive_doubles == MAX_CONSECUTIVE_DOUBLES - 1 else None
    at_risk = None if victim is None else victim.position
    return game.current_player, game.winner, game.consecutive_doubles, at_risk, _layout(game)


def _step_key(turn: TurnState) -> Hashable:
    """
    Identifica un estado A MITAD de tirada para la tabla de transposición.
    Además de las fichas, cuenta lo que decide cómo sigue la tirada: dados
    usados, bonos en cola, la decisión pendiente, la jugada vedada tras
    romper un bloqueo con dobles (casilla de la ficha que se quedó y
    casilla donde no puede caer) y la casilla de la última ficha movida
    (víctima del tercer doble). La identidad de las fichas no importa: dos
    del mismo color en la misma casilla son intercambiables.
    """
    game = turn.game
    positions = {p.id: p.position for p in game.all_pieces()}
    last = None
    if game.last_moved_piece_id is not None:
        last = (game.last_moved_piece_id[0], str(positions.get(game.last_moved_piece_id)))
    ban = rebuild_ban(turn)
    banned = None if ban is None else (str(positions[ban[0]]), ban[1])
    pending = turn.pending
    decision = None if pending is None else (pending.kind, pending.bonus_steps, pending.forced)
    return (
        game.current_player,
        game.winner,
        game.consecutive_doubles,
        last,
        banned,
        _layout(game),
        turn.dice_used,
        turn.bonus_queue,
        decision,
    )


def roll_paths(turn: TurnState) -> List[Tuple[TurnState, Tuple[Action, ...]]]:
    """
    Cada posición distinta en la que puede acabar la tirada, con UNA forma
    de llegar a ella (las jugadas en orden). Cada estado intermedio se
    expande una sola vez, llegue por el orden que llegue.
    """
    if turn.pending is None:
        return [(turn, ())]
    ends: Dict[Hashable, Tuple[TurnState, Tuple[Action, ...]]] = {}
    expanded = set()
    stack: List[Tuple[TurnState, Tuple[Action, ...]]] = [(turn, ())]
    while stack:
        current, actions = stack.pop()
        if current.pending is None:
            ends.setdefault(position_key(current), (current, actions))
            continue
        key = _step_key(current)
        if key in expanded:
            continue
        expanded.add(key)
        for action in legal_actions(current):
            stack.append((play(current, action), actions + (action,)))
    return list(ends.values())


def roll_ends(turn: TurnState) -> List[TurnState]:
    """Cada posición distinta en la que puede acabar la tirada (la propia `turn` si ya terminó)."""
    return [end for end, _ in roll_paths(turn)]


class RollAnalysis:
    """Las formas de jugar lo que queda de una tirada, de mejor a peor (con qué profundidad y gemas se miró)."""

    def __init__(self, lines: Sequence[Line], depth: int, gems: Optional[Gems] = None):
        self.depth = depth
        self.gems = gems
        # Las miradas a dos tiradas van arriba; el orden estable desempata igual siempre
        self.lines = sorted(lines, key=lambda line: (line.deep, line.value), reverse=True)

    @property
    def best(self) -> Line:
        return self.lines[0]

    @property
    def player(self) -> str:
        """Quién decide la tirada (los valores de las líneas son para él)."""
        return self.lines[0].steps[0][0].game.current_player

    def ranking(self) -> List[RankedAction]:
        """Cada primera jugada con la mejor línea que empieza por ella; la primera es la del plan."""
        best = {}
        for line in self.lines:
            best.setdefault(line.steps[0][1], line)
        return [self._ranked(action, line) for action, line in best.items()]

    def plan(self) -> List[Tuple[TurnState, RankedAction]]:
        """Pasos de la mejor línea; todos llevan el valor de cómo queda la tirada."""
        line = self.best
        return [(before, self._ranked(action, line)) for before, action in line.steps]

    def continue_from(self, turn: TurnState) -> Optional["RollAnalysis"]:
        """El mismo análisis visto desde un estado de esta tirada; None si no pasa por aquí."""
        rest = []
        for line in self.lines:
            index = next((i for i, (before, _) in enumerate(line.steps) if before == turn), None)
            if index is not None:
                rest.append(replace(line, steps=line.steps[index:]))
        if not rest or (self.depth >= 2 and not any(line.deep for line in rest)):
            return None
        return RollAnalysis(rest, self.depth, self.gems)

    def _ranked(self, action: Action, line: Line) -> RankedAction:
        return RankedAction(action, line.value, rough=self.depth >= 2 and not line.deep)