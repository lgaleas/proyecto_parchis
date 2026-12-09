# backend/app/training/evaluate.py
"""
Mide la fuerza de un modelo repartiendo las partidas entre procesos (los de
fondo de app/paralelo.py). Se lanza desde la web: POST /informes/fuerza.

Las partidas se juegan por PARES: mismos dados, colores cambiados (la suerte
se cancela en gran parte dentro de cada par). El margen es el del 95 % con la
varianza de los pares, el mismo criterio que usa el entrenamiento para
promover campeones.

Usa una semilla distinta de las que ya usaste para decidir: repetir los
mismos dados una y otra vez es sobreajustar la elección a esos dados.
La profundidad 2 es muy lenta: úsala con pocas partidas (200-300).
"""

import random
from multiprocessing import get_context
from typing import Dict, List, Optional, Tuple

from .. import paralelo
from ..ai.agent import load_agent
from ..ai.policy import AgentPolicy
from .match import HeuristicPolicy, Policy, RandomPolicy
from .optimizer_utils import split
from .selfplay import Score, pair_scores, score_of

CANDIDATE = "candidato"
AI_RIVAL = "ia"
HEURISTIC = "heuristica"
RANDOM = "azar"

_policies: Dict[str, AgentPolicy] = {}


def _init(path: str, depth: int, rival_path: Optional[str], rival_depth: int) -> None:
    paralelo.init_child(paralelo.BACKGROUND_NICE)
    _policies[CANDIDATE] = AgentPolicy(load_agent(path, depth=depth))
    if rival_path is not None:
        _policies[AI_RIVAL] = AgentPolicy(load_agent(rival_path, depth=rival_depth))


def _rival(name: str, seed: int) -> Policy:
    if name == AI_RIVAL:
        return _policies[AI_RIVAL]
    if name == RANDOM:
        return RandomPolicy(random.Random(seed))
    return HeuristicPolicy()


def _task(task: Tuple[str, int, int]) -> List[float]:
    rival_name, pairs, seed = task
    return pair_scores(_policies[CANDIDATE], _rival(rival_name, seed), pairs, seed)


def _verdict(score: Score) -> str:
    if score.rate - score.margin > 0.5:
        return "candidato"
    if score.rate + score.margin < 0.5:
        return "rival"
    return "empate"  # empate técnico: más partidas para decidir


def evaluate_model(
    model_path: str,
    games: int = 2000,
    seed: int = 12345,
    depth: int = 0,
    rival_path: Optional[str] = None,
    rival_depth: Optional[int] = None,
    against_random: bool = False,
    processes: Optional[int] = None,
) -> dict:
    """
    Candidato contra la heurística, contra otra IA (si se indica modelo o
    profundidad del rival) y, si se pide, contra el azar. `victorias` es la
    puntuación media del candidato (0..1) con su `margen` al 95 %.
    """
    ai_rival = rival_path is not None or rival_depth is not None
    if ai_rival and rival_path is None:
        rival_path = model_path
    rival_depth = rival_depth or 0
    for path in {model_path, rival_path} - {None}:
        if load_agent(path) is None:
            raise ValueError(f"No pude cargar {path}")

    workers = processes or paralelo.background_processes()
    pairs = max(1, games // 2)
    rivals = [AI_RIVAL] if ai_rival else [HEURISTIC]
    if against_random:
        rivals.append(RANDOM)

    rows = []
    initargs = (model_path, depth, rival_path, rival_depth)
    with get_context("spawn").Pool(workers, initializer=_init, initargs=initargs) as pool:
        for rival in rivals:
            tasks = [(rival, n, seed + i) for i, n in enumerate(split(pairs, workers))]
            score = score_of([s for part in pool.map(_task, tasks) for s in part])
            rows.append({
                "rival": rival,
                "modelo": rival_path if rival == AI_RIVAL else None,
                "profundidad": rival_depth if rival == AI_RIVAL else None,
                "victorias": score.rate,
                "margen": score.margin,
                "pares": score.pairs,
                "veredicto": _verdict(score),
            })
    return {
        "candidato": {"modelo": model_path, "profundidad": depth},
        "semilla": seed,
        "procesos": workers,
        "rivales": rows,
    }