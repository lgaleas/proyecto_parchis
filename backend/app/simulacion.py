# backend/app/simulacion.py
"""
Partidas simuladas hasta el final (IA contra IA, dados al azar) repartidas
entre procesos. Las usan el analizador, la calibración y comparar.
"""

import random
from multiprocessing import get_context
from typing import Dict, Hashable, Iterator, List, NamedTuple, Optional, Sequence, Tuple

from . import paralelo
from .ai.agent import load_agent
from .ai.policy import AgentPolicy
from .engine.constants import PLAYERS
from .engine.engine import TurnState
from .training.match import play_from

CHUNK = 25
CUT = 0.5

Job = Tuple[Hashable, TurnState, str, int]
_Task = Tuple[Hashable, TurnState, str, int, int]

_policy = None


class Simulated(NamedTuple):
    wins: Dict[Hashable, List[float]]
    cut: int


def _init(path: str) -> None:
    global _policy
    paralelo.init_child(paralelo.BACKGROUND_NICE)
    agent = load_agent(path, depth=0)
    if agent is None:
        raise RuntimeError(f"No se pudo cargar el modelo {path}")
    _policy = AgentPolicy(agent)


def _outcome(winner: Optional[str], me: str) -> float:
    return CUT if winner is None else float(winner == me)


def _run(task: _Task) -> Tuple[Hashable, int, List[float]]:
    key, turn, me, first_seed, count = task
    policies = {player: _policy for player in PLAYERS}
    results = [
        _outcome(play_from(turn, policies, random.Random(seed)).winner, me)
        for seed in range(first_seed, first_seed + count)
    ]
    return key, first_seed, results


def _chunks(total: int, size: int) -> Iterator[Tuple[int, int]]:
    for first in range(0, total, size):
        yield first, min(size, total - first)


def simulate(
    jobs: Sequence[Job],
    simulations: int,
    model_path: str,
    processes: Optional[int] = None,
) -> Simulated:
    """Resultados de cada trabajo (ordenados por semilla) y cuántas partidas se cortaron."""
    if load_agent(model_path, depth=0) is None:
        raise ValueError(f"No se pudo cargar el modelo {model_path}")
    workers = processes or paralelo.background_processes()
    tasks: List[_Task] = [
        (key, turn, me, seed + first, count)
        for key, turn, me, seed in jobs
        for first, count in _chunks(simulations, CHUNK)
    ]
    parts: Dict[Hashable, Dict[int, List[float]]] = {}
    with get_context("spawn").Pool(workers, initializer=_init, initargs=(model_path,)) as pool:
        for key, first, results in pool.imap_unordered(_run, tasks):
            parts.setdefault(key, {})[first] = results

    merged = {key: [r for first in sorted(chunks) for r in chunks[first]] for key, chunks in parts.items()}
    cut = sum(r == CUT for results in merged.values() for r in results)
    return Simulated(merged, cut)