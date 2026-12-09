# backend/app/ai/agent.py
"""
El agente: valora posiciones con la red y busca a 0, 1 o 2 tiradas.

Profundidad 2 (la de la web): las mejores jugadas a una tirada
(DEEP_CANDIDATES dentro de DEEP_WINDOW) se miran a dos. En cada tirada del
rival solo se siguen sus REPLY_CANDIDATES mejores respuestas (la lista
corta). Esa lista sale de la MISMA pasada a una tirada que ya valoró esas
respuestas (keep=True): con el pool la calculan los procesos hijos y el
proceso principal no vuelve a codificar ni a valorar nada.

Tiradas distintas llevan a menudo a la MISMA posición (1-4 y 2-3 sacan la
misma ficha; si nadie puede mover, todas las tiradas sin 5 dejan el tablero
igual). _roll_values agrupa las posiciones idénticas (game_key) y valora
cada una una sola vez.

recall() devuelve un análisis ya hecho sin calcular ni esperar al candado:
lo usa quien no puede permitirse esperar (registrar una jugada).

El adaptador a la interfaz Policy vive en ai/policy.py (AgentPolicy).
"""

import os
import threading
import warnings
from collections import deque
from contextlib import contextmanager
from dataclasses import replace
from typing import Deque, Dict, Hashable, Iterator, List, Optional, Protocol, Sequence, Tuple

import numpy as np

from ..engine.constants import PLAYERS
from ..engine.engine import Action, TurnState, roll_dice
from ..engine.state import GameState
from .cache_rasgos import ENCODING_CACHE_SIZE, configure_encoding_cache
from .evaluator import Cancelled, Evaluator
from .features import DICE_OUTCOMES
from .jugadas import Line, RankedAction, RollAnalysis, position_key, roll_ends, roll_lines, roll_paths
from .model import ValueNet, load_model
from .rotadas import Dice, Gems, Rotations, expected_roll, roll_average

DEFAULT_MODEL_PATH = os.environ.get("PARCHIS_MODEL", "models/parchis.pt")
DEEP_CANDIDATES = 4
DEEP_WINDOW = 0.04
REPLY_CANDIDATES = 2
REPLY_WINDOW = 0.02
REMEMBERED_ROLLS = 8
PARALLEL_MIN_UNITS = 16

Features = Dict[str, np.ndarray]
Tables = List[Dict[Dice, float]]
Replies = Dict[Dice, Tuple[str, Tuple[GameState, ...]]]  # tirada -> (quién la juega, finales que se siguen)
Searched = Tuple[Tables, List[Optional[Replies]]]


class ParallelSearch(Protocol):
    def shallow(
        self, games: Sequence[GameState], perspective: str, cancel: Optional[threading.Event], keep: bool = False,
    ) -> Optional[Searched]: ...


def game_key(game: GameState) -> Hashable:
    """
    Identifica una posición con la tirada terminada por todo lo que decide
    cómo sigue: quién tira, ganador, dobles seguidos, dónde está cada color
    (las fichas del mismo color son intercambiables) y, solo con dobles
    seguidos, la casilla de la última ficha movida (sin dobles, roll_dice
    la olvida).
    """
    last = None
    if game.consecutive_doubles and game.last_moved_piece_id is not None:
        moved = next((p for p in game.all_pieces() if p.id == game.last_moved_piece_id), None)
        if moved is not None:
            last = (moved.id[0], str(moved.position))
    layout = tuple(tuple(sorted(str(p.position) for p in game.player_pieces(player))) for player in PLAYERS)
    return game.current_player, game.winner, game.consecutive_doubles, last, layout


class Agent:
    def __init__(
        self,
        model: ValueNet,
        depth: int = 0,
        candidates: int = DEEP_CANDIDATES,
        window: float = DEEP_WINDOW,
        replies: int = REPLY_CANDIDATES,
        reply_window: float = REPLY_WINDOW,
        parallel: Optional[ParallelSearch] = None,
    ):
        if depth not in (0, 1, 2):
            raise ValueError("La profundidad debe ser 0, 1 o 2")
        if candidates < 1 or replies < 1:
            raise ValueError("Hay que examinar al menos una posición")

        self.evaluator = Evaluator(model)
        self.depth = depth
        self.candidates = candidates
        self.window = window
        self.replies = replies
        self.reply_window = reply_window
        self.parallel = parallel
        self._recent: Deque[RollAnalysis] = deque(maxlen=REMEMBERED_ROLLS)
        self._cancel: Optional[threading.Event] = None
        self._lock = threading.RLock()
        # Listas cortas de la búsqueda en curso: id(partida) -> (partida, respuestas). Se vacía al terminar.
        self._kept: Dict[int, Tuple[GameState, Replies]] = {}

    @contextmanager
    def cancellable(self, token: threading.Event) -> Iterator[None]:
        with self._lock:
            self._cancel = token
            self.evaluator.set_cancel_token(token)
            try:
                yield
            finally:
                self._cancel = None
                self.evaluator.set_cancel_token(None)

    def clear_cache(self) -> None:
        with self._lock:
            self.evaluator.clear_cache()
            self._recent.clear()

    def win_probabilities(self, turns: Sequence[TurnState], perspective: str) -> List[float]:
        return self.evaluator.win_probabilities(turns, perspective)

    def features_of(self, turn: TurnState) -> Features:
        return self.evaluator.features_of(turn)

    def shortlist(self, ends: Sequence[TurnState], chooser: str) -> List[TurnState]:
        """Las respuestas de `chooser` que merece la pena seguir: sus REPLY_CANDIDATES mejores dentro de REPLY_WINDOW."""
        if len(ends) == 1:
            return list(ends)
        scores = self.win_probabilities(ends, chooser)
        order = sorted(range(len(ends)), key=scores.__getitem__, reverse=True)
        best = scores[order[0]]
        return [ends[i] for i in order[: self.replies] if best - scores[i] <= self.reply_window]

    def roll_options(self, turn: TurnState) -> List[Tuple[TurnState, Tuple[Action, ...], float]]:
        with self._lock:
            paths = roll_paths(turn)
            values = self.win_probabilities([end for end, _ in paths], turn.game.current_player)
            return [(end, actions, value) for (end, actions), value in zip(paths, values)]

    def plan_roll(self, turn: TurnState) -> Tuple[Tuple[Action, ...], float]:
        if self.depth == 0:
            options = self.roll_options(turn)
            _, actions, value = max(options, key=lambda option: option[2])
            return actions, value
        best = self.analyze(turn).best
        return tuple(action for _, action in best.steps), best.value

    def dice_values(
        self, game: GameState, perspective: str, depth: int = 1, rotations: Optional[Rotations] = None,
    ) -> Dict[Dice, float]:
        with self._lock:
            if depth <= 1:
                return self._shallow_dice_values([game], perspective)[0]
            try:
                return self._deep_dice_values([game], perspective, rotations)[0]
            finally:
                self._kept.clear()

    def recall(self, turn: TurnState, depth: Optional[int] = None, gems: Optional[Gems] = None) -> Optional[RollAnalysis]:
        """
        El análisis de esta tirada si ya se hizo (con la misma profundidad y
        gemas); None si no. No calcula nada ni espera al candado de la búsqueda.
        """
        depth = self.depth if depth is None else depth
        for known in reversed(list(self._recent)):
            if known.depth == depth and known.gems == gems:
                rest = known.continue_from(turn)
                if rest is not None:
                    return rest
        return None

    def analyze(self, turn: TurnState, depth: Optional[int] = None, gems: Optional[Gems] = None) -> RollAnalysis:
        depth = self.depth if depth is None else depth
        if turn.pending is None:
            raise ValueError("No hay ninguna decisión pendiente")
        with self._lock:
            known = self.recall(turn, depth, gems)
            if known is not None:
                return known
            analysis = self._analyze(turn, depth, gems)
            self._recent.append(analysis)
            return analysis

    def rank(self, turn: TurnState, depth: Optional[int] = None) -> List[RankedAction]:
        if turn.pending is None:
            return []
        return self.analyze(turn, depth).ranking()

    def position_value(
        self,
        turn: TurnState,
        perspective: str,
        ranking: Optional[List[RankedAction]] = None,
    ) -> float:
        game = turn.game
        if game.is_game_over:
            return float(game.winner == perspective)
        with self._lock:
            if turn.pending is None:
                remembered = self._remembered(turn, perspective)
                return remembered if remembered is not None else self._expected_after_roll(game, perspective, 1)
            ranking = ranking if ranking is not None else self.rank(turn, min(self.depth, 1))
            best = ranking[0].win_probability
            return best if game.current_player == perspective else 1.0 - best

    def _remembered(self, turn: TurnState, perspective: str) -> Optional[float]:
        key = position_key(turn)
        for analysis in reversed(list(self._recent)):
            line = next((line for line in analysis.lines if line.key == key), None)
            if line is not None:
                return line.value if analysis.player == perspective else 1.0 - line.value
        return None

    def _analyze(self, turn: TurnState, depth: int, gems: Optional[Gems]) -> RollAnalysis:
        player = turn.game.current_player
        rotations = gems.at(turn.game) if gems is not None else None
        lines = roll_lines(turn)
        keys = [position_key(line.end) for line in lines]
        ends = dict(zip(keys, (line.end for line in lines)))
        unique = list(ends)
        try:
            shallow = self._values([ends[k] for k in unique], player, min(depth, 1), rotations, keep=depth >= 2)
            values = dict(zip(unique, shallow))
            deep = set()
            if depth >= 2:
                chosen = self._deep_candidates(unique, values)
                for key, value in zip(chosen, self._values([ends[k] for k in chosen], player, 2, rotations)):
                    values[key] = value
                    deep.add(key)
        finally:
            self._kept.clear()

        scored = [replace(line, key=key, value=values[key], deep=key in deep) for line, key in zip(lines, keys)]
        return RollAnalysis(scored, depth, gems)

    def _deep_candidates(self, keys: Sequence[Hashable], values: Dict[Hashable, float]) -> List[Hashable]:
        ranked = sorted(keys, key=values.__getitem__, reverse=True)
        best = values[ranked[0]]
        return [key for key in ranked[: self.candidates] if best - values[key] <= self.window]

    def _keep(self, games: Sequence[GameState], replies: Sequence[Optional[Replies]]) -> None:
        for game, row in zip(games, replies):
            self._kept[id(game)] = (game, row)

    def _kept_of(self, game: GameState) -> Optional[Replies]:
        entry = self._kept.get(id(game))
        return entry[1] if entry is not None and entry[0] is game else None

    def _shallow_dice_values(self, games: Sequence[GameState], perspective: str, keep: bool = False) -> Tables:
        """Lo que vale cada tirada de cada posición jugándola entera. keep=True guarda además las listas cortas."""
        if self.parallel is not None and len(games) * len(DICE_OUTCOMES) >= PARALLEL_MIN_UNITS:
            self.evaluator.check_cancelled()
            found = self.parallel.shallow(games, perspective, self._cancel, keep)
            if found is not None:
                tables, replies = found
                if keep:
                    self._keep(games, replies)
                return tables

        states: List[TurnState] = []
        groups = []
        for index, game in enumerate(games):
            for d1, d2, _ in DICE_OUTCOMES:
                rolled = roll_dice(game, d1, d2)
                start = len(states)
                states.extend(roll_ends(rolled))
                groups.append((index, (d1, d2), rolled.game.current_player, start, len(states)))

        values = self.win_probabilities(states, perspective)
        tables: Tables = [{} for _ in games]
        replies: List[Replies] = [{} for _ in games]
        for index, dice, chooser, start, end in groups:
            found = values[start:end]
            tables[index][dice] = max(found) if chooser == perspective else min(found)
            if keep:
                replies[index][dice] = (chooser, tuple(t.game for t in self.shortlist(states[start:end], chooser)))
        if keep:
            self._keep(games, replies)
        return tables

    def _deep_dice_values(self, games: Sequence[GameState], perspective: str, rotations: Optional[Rotations]) -> Tables:
        missing = [game for game in games if self._kept_of(game) is None]
        if missing:
            self._shallow_dice_values(missing, perspective, keep=True)

        pool: List[GameState] = []
        plans = []
        for index, game in enumerate(games):
            row = self._kept_of(game)
            for d1, d2, _ in DICE_OUTCOMES:
                chooser, ends = row[(d1, d2)]
                start = len(pool)
                pool.extend(ends)
                plans.append((index, (d1, d2), chooser, start, len(pool)))

        values = self._roll_values(pool, perspective, 1, rotations)
        tables: Tables = [{} for _ in games]
        for index, dice, chooser, start, end in plans:
            found = values[start:end]
            tables[index][dice] = max(found) if chooser == perspective else min(found)
        return tables

    def _values(
        self, turns: Sequence[TurnState], perspective: str, depth: int,
        rotations: Optional[Rotations] = None, keep: bool = False,
    ) -> List[float]:
        if depth == 0:
            return self.win_probabilities(turns, perspective)
        return self._roll_values([t.game for t in turns], perspective, depth, rotations, keep)

    def _roll_values(
        self, games: Sequence[GameState], perspective: str, depth: int,
        rotations: Optional[Rotations] = None, keep: bool = False,
    ) -> List[float]:
        """
        Lo que vale cada posición (con la tirada terminada) mirando `depth`
        tiradas por delante. Las posiciones idénticas se valoran una sola vez.
        """
        result = [float(g.winner == perspective) for g in games]
        slots: Dict[Hashable, List[int]] = {}
        pending: List[GameState] = []
        for i, game in enumerate(games):
            if game.is_game_over:
                continue
            key = game_key(game)
            if key not in slots:
                slots[key] = []
                pending.append(game)
            slots[key].append(i)
        if not pending:
            return result

        if depth == 1:
            tables = self._shallow_dice_values(pending, perspective, keep)
        else:
            tables = self._deep_dice_values(pending, perspective, rotations)
        for indices, game, table in zip(slots.values(), pending, tables):
            value = expected_roll(table, game.current_player, perspective, rotations)
            for i in indices:
                result[i] = value
        return result

    def _expected_after_roll(self, game: GameState, perspective: str, depth: int, rotations: Optional[Rotations] = None) -> float:
        values = self.dice_values(game, perspective, depth, rotations)
        return expected_roll(values, game.current_player, perspective, rotations)


def load_agent(path: str = DEFAULT_MODEL_PATH, depth: int = 0) -> Optional[Agent]:
    if not os.path.exists(path):
        return None
    try:
        model = load_model(path)
    except ValueError as exc:
        warnings.warn(str(exc))
        return None
    return Agent(model, depth)


__all__ = [
    "Agent",
    "Cancelled",
    "DEFAULT_MODEL_PATH",
    "Dice",
    "ENCODING_CACHE_SIZE",
    "Line",
    "RankedAction",
    "Replies",
    "RollAnalysis",
    "Searched",
    "Tables",
    "configure_encoding_cache",
    "load_agent",
    "position_key",
    "roll_average",
    "roll_ends",
]