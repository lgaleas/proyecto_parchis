# backend/app/ai/policy.py
from typing import List

from ..engine.engine import Action, TurnState, legal_actions
from .agent import Agent


class AgentPolicy:
    """
    Adaptador a la interfaz Policy: al empezar cada tirada decide la tirada
    entera (plan_roll) y entrega sus jugadas una a una. Si el estado no
    encaja con el plan (otra tirada, o una partida cortada a medias), se
    vuelve a planificar.
    """

    def __init__(self, agent: Agent):
        self._agent = agent
        self._queue: List[Action] = []
        self._roll = None

    def choose(self, turn: TurnState) -> Action:
        roll = (turn.game.current_player, turn.dice_values)
        if not (self._queue and self._roll == roll and self._queue[0] in legal_actions(turn)):
            self._queue = list(self._agent.plan_roll(turn)[0])
            self._roll = roll
        return self._queue.pop(0)