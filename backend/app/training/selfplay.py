# backend/app/training/selfplay.py
"""
Lo que corre en los procesos hijos del entrenamiento: autojuego con
objetivos TD(λ) y partidas de evaluación.

Objetivos: λ-retornos sobre las posiciones en que queda cada tirada con
decisión (afterstates), siempre desde el color de referencia, más la misma
posición vista por el otro color con la etiqueta complementaria.

- Si una tirada se jugó explorando, la traza se corta: la posición anterior
  aprende el valor de la MEJOR línea de esa tirada, no lo que pasó tras una
  jugada que la política no habría hecho.
- Cada tirada con decisión deja exactamente UNA elección (RollChoice) y un
  afterstate: si la política vuelve a planificar a mitad de tirada, se
  sustituye la elección en vez de añadir otra. Si aun así no cuadran, no se
  corta la traza (mejor un objetivo algo sesgado que uno desplazado de tirada).
- La posición final de una partida terminada no se entrena ni entra en las
  métricas: la red nunca la valora (el agente usa el resultado exacto) y su
  error es 0 por construcción, lo que abarataba el Brier de la fase final.
  Sí entra en el cálculo de los λ-retornos.

Evaluación: partidas por pares con los mismos dados y los colores
cambiados; cada par puntúa 0, ½ o 1 y el margen sale de la varianza de los
pares (la suerte se cancela en gran parte dentro de cada par).
"""

import math
import random
from dataclasses import dataclass
from typing import Dict, List, Mapping, NamedTuple, Optional, Sequence, Tuple

import numpy as np
import torch

from ..ai.agent import Agent
from ..ai.features import FEATURE_SIZE
from ..ai.model import ValueNet
from ..ai.policy import AgentPolicy
from ..engine.constants import PLAYERS
from ..engine.engine import Action, TurnState, legal_actions
from .match import GameRecord, HeuristicPolicy, Policy, play_game
from .metricas import SelfPlayStats

REFERENCE, MIRROR = PLAYERS
Weights = Dict[str, np.ndarray]
HEURISTIC, CHAMPION, REFERENCE_RIVAL = "heuristica", "campeon", "referencia"
Z95 = 1.96
SMALL_SAMPLE = 30           # con menos pares, margen conservador (desviación máxima posible: ½)
PAIR_SEED_STRIDE = 1_000_003


@dataclass(frozen=True)
class Exploration:
    epsilon: float = 0.0
    window: Optional[float] = None

    def pick(self, values: Sequence[float], best: int, rng: random.Random) -> int:
        if self.epsilon <= 0 or len(values) < 2 or rng.random() >= self.epsilon:
            return best
        top = values[best]
        others = [
            i for i, value in enumerate(values)
            if i != best and (self.window is None or top - value <= self.window)
        ]
        return rng.choice(others) if others else best


SelfPlayTask = Tuple[Weights, int, int, Exploration, float]
# (candidato, nombre del rival, pares, semilla, pesos del rival o None, profundidad)
EvaluationTask = Tuple[Weights, str, int, int, Optional[Weights], int]


@dataclass(frozen=True)
class RollChoice:
    explored: bool
    greedy: float  # valor de la mejor línea de la tirada, desde el color de referencia


class SelfPlayPolicy:
    """Decide cada tirada entera con la red (profundidad 0) y deja una RollChoice por tirada."""

    def __init__(self, agent: Agent, exploration: Exploration, rng: random.Random):
        self._agent = agent
        self._exploration = exploration
        self._rng = rng
        self._queue: List[Action] = []
        self._roll = None
        self.rolls: List[RollChoice] = []

    def reset(self) -> None:
        self._queue = []
        self._roll = None
        self.rolls = []

    def choose(self, turn: TurnState) -> Action:
        roll = (turn.game.current_player, turn.dice_values)
        if not (self._queue and self._roll == roll and self._queue[0] in legal_actions(turn)):
            # Cola vacía o de otra tirada: empieza una tirada nueva. Si no, se replanifica la misma.
            self._plan(turn, new_roll=not self._queue or self._roll != roll)
            self._roll = roll
        return self._queue.pop(0)

    def _plan(self, turn: TurnState, new_roll: bool) -> None:
        options = self._agent.roll_options(turn)
        values = [value for _, _, value in options]
        best = max(range(len(values)), key=values.__getitem__)
        chosen = self._exploration.pick(values, best, self._rng)
        greedy = values[best] if turn.game.current_player == REFERENCE else 1.0 - values[best]
        choice = RollChoice(explored=chosen != best, greedy=greedy)
        if new_roll or not self.rolls:
            self.rolls.append(choice)
        else:
            self.rolls[-1] = choice
        self._queue = list(options[chosen][1])


def lambda_returns(
    values: List[float],
    final: float,
    lam: float,
    cuts: Optional[Mapping[int, float]] = None,
) -> List[float]:
    """
    G_t = (1 − λ)·V_{t+1} + λ·G_{t+1}, con G_{T−1} = resultado. Si la tirada
    t+1 se exploró, G_t = valor de su mejor línea (corte de la traza).
    """
    cuts = cuts or {}
    returns = [0.0] * len(values)
    target = final
    for t in reversed(range(len(values))):
        returns[t] = target
        target = cuts[t] if t in cuts else (1 - lam) * values[t] + lam * target
    return returns


def aligned_rolls(record: GameRecord, rolls: Sequence[RollChoice]) -> Tuple[Sequence[RollChoice], bool]:
    """
    Elecciones por tirada alineadas con los afterstates. Una de más solo es
    válida si la partida se cortó a mitad de tirada (sin ganador).
    """
    n = len(record.afterstates)
    if len(rolls) == n or (record.winner is None and len(rolls) == n + 1):
        return rolls[:n], True
    return (), False


@dataclass(frozen=True)
class Batch:
    features: np.ndarray
    labels: np.ndarray
    values: List[float]          # lo que predijo la red en las posiciones entrenadas
    outcome: Optional[float]


class SelfPlayResult(NamedTuple):
    features: np.ndarray
    labels: np.ndarray
    stats: SelfPlayStats


def _empty_arrays() -> Tuple[np.ndarray, np.ndarray]:
    return np.empty((0, FEATURE_SIZE), dtype=np.float32), np.empty(0, dtype=np.float32)


def training_batch(
    record: GameRecord,
    agent: Agent,
    lam: float,
    rolls: Sequence[RollChoice] = (),
) -> Batch:
    values = agent.win_probabilities(record.afterstates, REFERENCE)
    outcome = None if record.winner is None else float(record.winner == REFERENCE)
    final = values[-1] if outcome is None else outcome
    cuts = {t: choice.greedy for t, choice in enumerate(rolls[: len(values)]) if choice.explored}
    targets = lambda_returns(values, final, lam, cuts)

    # La posición terminal (si la hay) ya cumplió su papel en los λ-retornos
    keep = len(values) - int(record.afterstates[-1].game.is_game_over)
    if keep <= 0:
        features, labels = _empty_arrays()
        return Batch(features, labels, [], outcome)

    encoded = [agent.features_of(s) for s in record.afterstates[:keep]]
    features = [e[REFERENCE] for e in encoded] + [e[MIRROR] for e in encoded]
    labels = targets[:keep] + [1.0 - t for t in targets[:keep]]
    return Batch(
        np.stack(features).astype(np.float32, copy=False),
        np.asarray(labels, dtype=np.float32),
        values[:keep],
        outcome,
    )


def model_weights(model: ValueNet) -> Weights:
    return {name: tensor.detach().cpu().numpy().copy() for name, tensor in model.state_dict().items()}


# --- Procesos hijos ---

_nets: Dict[Tuple[str, int], ValueNet] = {}


def _net(role: str, weights: Weights) -> ValueNet:
    """Una red por rol y tamaño, reutilizada entre tareas (se reconstruye solo si cambia el tamaño)."""
    hidden = int(weights["layers.0.weight"].shape[0])
    key = (role, hidden)
    net = _nets.get(key)
    if net is None:
        net = ValueNet(hidden).eval()
        _nets[key] = net
    net.load_state_dict({name: torch.from_numpy(array) for name, array in weights.items()})
    return net


def _agent_with(role: str, weights: Weights, depth: int = 0) -> Agent:
    """Agente nuevo (caché vacía): la caché del agente asume pesos fijos."""
    return Agent(_net(role, weights), depth=depth)


def self_play_task(task: SelfPlayTask) -> SelfPlayResult:
    weights, seed, games, exploration, lam = task
    agent = _agent_with("autojuego", weights)
    rng = random.Random(seed)
    policy = SelfPlayPolicy(agent, exploration, rng)
    policies = {player: policy for player in PLAYERS}

    stats = SelfPlayStats()
    features, labels = [], []
    for _ in range(games):
        policy.reset()
        record = play_game(policies, rng)
        if not record.afterstates:
            continue
        choices, aligned = aligned_rolls(record, policy.rolls)
        batch = training_batch(record, agent, lam, choices)
        if len(batch.labels):
            features.append(batch.features)
            labels.append(batch.labels)
        explored = sum(choice.explored for choice in policy.rolls)
        stats.record_game(batch.values, batch.outcome, explored, aligned)

    if not features:
        empty_x, empty_y = _empty_arrays()
        return SelfPlayResult(empty_x, empty_y, stats)
    return SelfPlayResult(np.concatenate(features), np.concatenate(labels), stats)


# --- Evaluación por pares ---

@dataclass(frozen=True)
class Score:
    rate: float    # puntuación media por partida (0..1)
    margin: float  # margen al 95 %
    pairs: int


def score_of(scores: Sequence[float]) -> Score:
    """Media de las puntuaciones por par y su margen al 95 % con la varianza de los pares."""
    n = len(scores)
    if not n:
        return Score(0.5, 0.5, 0)
    mean = sum(scores) / n
    if n < SMALL_SAMPLE:
        margin = Z95 * 0.5 / math.sqrt(n)
    else:
        variance = sum((s - mean) ** 2 for s in scores) / (n - 1)
        margin = Z95 * math.sqrt(variance / n)
    return Score(mean, margin, n)


def pair_scores(candidate: Policy, rival: Policy, pairs: int, seed: int) -> List[float]:
    """
    Cada par: dos partidas con los mismos dados y los colores cambiados. El
    turno solo depende de los dados, así que cada lado recibe los dados que
    tuvo el otro. Puntuación del par = victorias del candidato / 2.
    """
    scores = []
    for pair in range(pairs):
        pair_seed = seed * PAIR_SEED_STRIDE + pair
        wins = 0
        for swap in (0, 1):
            color, rival_color = PLAYERS[swap], PLAYERS[1 - swap]
            record = play_game({color: candidate, rival_color: rival}, random.Random(pair_seed))
            wins += record.winner == color
        scores.append(wins / 2)
    return scores


def evaluation_task(task: EvaluationTask) -> List[float]:
    weights, rival_name, pairs, seed, rival_weights, depth = task
    candidate = AgentPolicy(_agent_with("candidato", weights, depth=depth))
    if rival_name == HEURISTIC:
        rival: Policy = HeuristicPolicy()
    else:
        if rival_weights is None:
            raise ValueError(f"Faltan los pesos del rival {rival_name}")
        rival = AgentPolicy(_agent_with("rival", rival_weights, depth=depth))
    return pair_scores(candidate, rival, pairs, seed)