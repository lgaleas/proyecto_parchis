"""
Partidas completas (o su continuación) entre dos políticas con dados al
azar que nadie controla, igual que en la mesa. Lo usan el entrenamiento,
la evaluación, el analizador de partidas y los tests. No depende de torch.
"""

import random
from dataclasses import dataclass
from typing import Dict, List, Optional, Protocol, Tuple

from ..ai.features import progress
from ..engine.constants import PLAYERS
from ..engine.engine import Action, TurnState, legal_actions, play, roll_dice
from ..engine.state import initial_state

MAX_STEPS = 5000  # tiradas + decisiones; corta partidas patológicas


class Policy(Protocol):
    def choose(self, turn: TurnState) -> Action: ...


@dataclass(frozen=True)
class GameRecord:
    afterstates: List[TurnState]  # cómo quedó cada tirada en la que alguien decidió (ya terminada), en orden
    winner: Optional[str]         # None si se cortó por MAX_STEPS


class RandomPolicy:
    def __init__(self, rng: random.Random):
        self._rng = rng

    def choose(self, turn: TurnState) -> Action:
        return self._rng.choice(legal_actions(turn))


class HeuristicPolicy:
    """Maximiza (mi avance − avance rival) tras la jugada: corre y captura, sin medir riesgos."""

    def choose(self, turn: TurnState) -> Action:
        player = turn.game.current_player
        opponent = turn.game.opponent(player)

        def score(action: Action) -> float:
            game = play(turn, action).game
            if game.winner == player:
                return float("inf")
            return progress(game, player) - progress(game, opponent)

        return max(legal_actions(turn), key=score)


def roll(rng: random.Random) -> Tuple[int, int]:
    return rng.randint(1, 6), rng.randint(1, 6)


def play_from(turn: TurnState, policies: Dict[str, Policy], rng: random.Random, max_steps: int = MAX_STEPS) -> GameRecord:
    """Sigue una partida desde cualquier estado (a mitad de tirada o esperando dados) hasta el final."""
    afterstates: List[TurnState] = []
    for _ in range(max_steps):
        if turn.game.is_game_over:
            break
        if turn.pending is None:
            turn = roll_dice(turn.game, *roll(rng))
            continue
        turn = play(turn, policies[turn.game.current_player].choose(turn))
        if turn.pending is None:  # la red solo aprende (y solo valora) tiradas terminadas
            afterstates.append(turn)
    return GameRecord(afterstates=afterstates, winner=turn.game.winner)


def play_game(policies: Dict[str, Policy], rng: random.Random, max_steps: int = MAX_STEPS) -> GameRecord:
    first = roll_dice(initial_state(rng.choice(PLAYERS)), *roll(rng))
    return play_from(first, policies, rng, max_steps)