# backend/app/training/rendimiento.py
"""
¿Cuánto rinde DE VERDAD? Informe LENTO: mide y devuelve los números a la web
(POST /informes/rendimiento, ver api/trabajos.py). Solo escribe con
`guardar` (y solo el barrido).

Tres pruebas:
1. autojuego: partidas de autojuego con objetivos TD en N procesos a la vez,
   como el entrenamiento, con los procesos ya arrancados y calentados antes
   de medir. Cifra comparable con «Ritmo de autojuego» (sin el ajuste de la
   red, que hace el proceso principal en paralelo).
2. barrido: lo mismo con varios números de procesos (por defecto, según la
   CPU). Comprueba que cada hijo usa un solo hilo de torch y dice cuál rinde
   más. Se elige el MENOR número a ≤ TOLERANCE del mejor: rinde lo mismo y
   deja CPU y memoria libres. Con `guardar` se escribe en
   ajustes/paralelo.json y app/paralelo.py lo usa como número de procesos
   por defecto en todo el sistema.
3. consejo: lo que tarda el consejo de la web (profundidad 2: el plan de una
   tirada sin dobles, el de una con dobles y la guía de dados) en serie y con
   el pool de búsqueda (ai/reparto.py), y si dan lo mismo. Las posiciones
   salen de tu última partida terminada (o de una de prueba si no hay).
   Mide "en frío": vacía la caché de rasgos de este proceso, así que el
   consejo en vivo la rehace después.

Hace falta que no haya un entrenamiento en marcha (api/trabajos.py lo
comprueba): con la CPU repartida las cifras salen falseadas.
"""

import os
import time
from multiprocessing import get_context
from typing import List, Optional, Sequence, Tuple

import torch

from .. import archivo, paralelo
from ..ai import gemas
from ..ai.agent import ENCODING_CACHE_SIZE, Agent, configure_encoding_cache, load_agent
from ..ai.dice_guide import dice_guide
from ..ai.model import load_model
from ..ai.reparto import SearchPool
from ..ai.rotadas import Gems, fixed_costs
from ..engine.engine import roll_dice
from ..engine.state import GameState, Piece
from ..replay import walk
from .selfplay import Exploration, Weights, model_weights, self_play_task
from .sistema import logical_cores, physical_cores

SELF_PLAY, SWEEP, ADVICE = "autojuego", "barrido", "consejo"  # pruebas que se pueden pedir
LAMBDA = 0.7
WARM_SECONDS = 0.3
TOLERANCE = 0.03     # a ≤ 3 % del mejor ritmo se queda el menor número de procesos
ADVICE_DEPTH = 2     # la de la web
ADVICE_GEMS = 2
PLAN, GUIDE = "plan", "guia"

Case = Tuple[str, str, object, str]  # (clave, PLAN o GUIDE, TurnState o GameState, quién eres)


def _system() -> dict:
    return {
        "hilos": logical_cores(),
        "nucleosFisicos": physical_cores(),
        "procesos": paralelo.processes(),
        "origenProcesos": paralelo.source(),  # forzado · medido · hilos
    }


def _check_processes(counts: Sequence[int]) -> None:
    limit = logical_cores()
    if any(n < 1 or n > limit for n in counts):
        raise ValueError(f"El contenedor solo ve {limit} hilos: usa entre 1 y {limit} procesos")


# --- Autojuego ---

def _init(cache: int) -> None:
    paralelo.init_child()
    configure_encoding_cache(cache)


def _ready(_: int) -> Tuple[int, int, int]:
    """Cada hijo dice quién es y cuántos hilos usa torch (deben ser 1 y 1)."""
    time.sleep(WARM_SECONDS)
    return os.getpid(), torch.get_num_threads(), torch.get_num_interop_threads()


def _measure(weights: Weights, procs: int, per_process: int, seed: int) -> dict:
    """Un punto de la medida: `procs` procesos jugando `per_process` partidas cada uno."""
    tasks = [(weights, seed + i, per_process, Exploration(), LAMBDA) for i in range(procs)]
    with get_context("spawn").Pool(procs, initializer=_init, initargs=(ENCODING_CACHE_SIZE,)) as pool:
        ready = pool.map(_ready, range(procs), chunksize=1)  # arrancar y calentar fuera de la medida
        start = time.perf_counter()
        results = pool.map(self_play_task, tasks, chunksize=1)
        elapsed = time.perf_counter() - start
    rate = procs * per_process / elapsed
    return {
        "procesos": procs,
        "partidasPorSegundo": rate,
        "porProceso": rate / procs,
        "decisionesPorSegundo": sum(r.stats.decisions for r in results) / elapsed,
        "segundos": elapsed,
        "torchUnHilo": {(intra, inter) for _, intra, inter in ready} == {(1, 1)},
        "respondieron": len({pid for pid, _, _ in ready}),
    }


def self_play(model_path: str, procs: Optional[int], per_process: int, seed: int) -> dict:
    procs = procs or paralelo.processes()
    _check_processes([procs])
    return {
        "prueba": SELF_PLAY,
        "modelo": model_path,
        "sistema": _system(),
        "partidasPorProceso": per_process,
        "puntos": [_measure(model_weights(load_model(model_path)), procs, per_process, seed)],
    }


def _sweep_points() -> List[int]:
    logical, physical = logical_cores(), physical_cores()
    points = {max(1, logical // 4), max(1, physical // 2), physical, (physical + logical) // 2, logical}
    return sorted(p for p in points if 1 <= p <= logical)


def sweep(model_path: str, points: Optional[Sequence[int]], per_process: int, seed: int, save: bool) -> dict:
    counts = sorted(set(points or _sweep_points()))
    _check_processes(counts)
    weights = model_weights(load_model(model_path))
    system = _system()
    measures = [_measure(weights, n, per_process, seed) for n in counts]
    rates = {m["procesos"]: m["partidasPorSegundo"] for m in measures}
    best = max(rates, key=rates.get)
    chosen = min(n for n, rate in rates.items() if rate >= (1 - TOLERANCE) * rates[best])
    return {
        "prueba": SWEEP,
        "modelo": model_path,
        "sistema": system,
        "partidasPorProceso": per_process,
        "puntos": measures,
        "masRapido": best,
        "elegido": chosen,  # el menor a ≤ tolerancia del mejor
        "tolerancia": TOLERANCE,
        "guardado": paralelo.save_measure(chosen, rates) if save else None,  # ruta, o None si no se guardó
    }


# --- Consejo de la web ---

def _synthetic() -> List[Case]:
    def pieces(prefix, positions):
        return [Piece(f"{prefix}{i + 1}", pos, i if pos == "home" else None) for i, pos in enumerate(positions)]

    game = GameState(
        pieces={"rojo": pieces("R", [10, 12, "home", "home"]), "amarillo": pieces("Y", [40, 50, "home", "home"])},
        current_player="rojo",
    )
    return [
        ("planSinDobles", PLAN, roll_dice(game, 3, 4), "rojo"),
        ("planConDobles", PLAN, roll_dice(game, 3, 3), "rojo"),
        ("guiaDados", GUIDE, game, "rojo"),
    ]


def _cases() -> Tuple[List[Case], Optional[str]]:
    """Posiciones de mitad de partida de tu última partida terminada (y su nombre), o las de prueba (None)."""
    for path in reversed(archivo.game_files((archivo.WON, archivo.LOST))):
        data = archivo.load(path)
        me = data["yo"]
        plain, doubles, waiting = [], [], []
        try:
            for step in walk(data):
                turn, entry = step.after, step.entry
                if turn.game.is_game_over:
                    continue
                if entry["tipo"] == "tirada" and entry["esMio"] and turn.pending is not None:
                    (doubles if entry["dados"][0] == entry["dados"][1] else plain).append(turn)
                elif turn.pending is None and turn.game.current_player == me:
                    waiting.append(turn.game)
        except (ValueError, KeyError):
            continue
        if plain and doubles and waiting:
            return [
                ("planSinDobles", PLAN, plain[len(plain) // 2], me),
                ("planConDobles", PLAN, doubles[len(doubles) // 2], me),
                ("guiaDados", GUIDE, waiting[len(waiting) // 2], me),
            ], os.path.basename(path)
    return _synthetic(), None


def _fresh_agent(model_path: str) -> Agent:
    configure_encoding_cache(ENCODING_CACHE_SIZE)  # en frío: sin rasgos de la medida anterior
    agent = load_agent(model_path, depth=ADVICE_DEPTH)
    if agent is None:
        raise ValueError(f"No pude cargar {model_path}")
    return agent


def _run(agent: Agent, case: Case, price):
    _, kind, state, me = case
    start = time.perf_counter()
    if kind == PLAN:
        result = agent.analyze(state, gems=Gems(me, ADVICE_GEMS, price))
    else:
        result = dice_guide(agent, state, me, ADVICE_DEPTH, rotations_left=ADVICE_GEMS, costs=price)
    return time.perf_counter() - start, result


def _compare(kind: str, a, b) -> Tuple[bool, float]:
    """(mismo consejo, mayor diferencia en P(ganar))."""
    if kind == PLAN:
        same = [x for _, x in a.best.steps] == [x for _, x in b.best.steps]
        va, vb = {line.key: line.value for line in a.lines}, {line.key: line.value for line in b.lines}
    else:
        same = a.rule == b.rule and [r.dice for r in a.rolls if r.rotate] == [r.dice for r in b.rolls if r.rotate]
        va, vb = {r.dice: r.win_probability for r in a.rolls}, {r.dice: r.win_probability for r in b.rolls}
    same = same and va.keys() == vb.keys()
    return same, max((abs(va[k] - vb[k]) for k in va.keys() & vb.keys()), default=0.0)


def advice(model_path: str, workers: int) -> dict:
    calibration = gemas.load()
    price = fixed_costs if calibration is None else calibration.costs
    cases, game_name = _cases()
    rows = []
    for case in cases:
        serial_time, serial = _run(_fresh_agent(model_path), case, price)
        pool = SearchPool(model_path, workers)
        try:
            pool.warm()
            agent = _fresh_agent(model_path)
            agent.parallel = pool
            pool_time, fast = _run(agent, case, price)
        finally:
            pool.close()
        same, diff = _compare(case[1], serial, fast)
        rows.append({
            "caso": case[0],
            "segundosSerie": serial_time,
            "segundosPool": pool_time,
            "aceleracion": serial_time / pool_time if pool_time > 0 else None,
            "mismoConsejo": same,
            "diferenciaMax": diff,
        })
    return {
        "prueba": ADVICE,
        "modelo": model_path,
        "sistema": _system(),
        "partida": game_name,  # None = posiciones de prueba (no hay partidas terminadas)
        "profundidad": ADVICE_DEPTH,
        "gemas": ADVICE_GEMS,
        "procesos": workers,
        "casos": rows,
    }


def measure_performance(
    kind: str,
    model_path: str,
    processes: Optional[int] = None,
    points: Optional[Sequence[int]] = None,
    per_process: int = 6,
    save: bool = False,
    seed: int = 0,
) -> dict:
    """Lanza la prueba pedida y devuelve sus números como datos (los textos los compone la web)."""
    if kind == SWEEP:
        return sweep(model_path, points, per_process, seed, save)
    if kind == ADVICE:
        workers = processes or paralelo.processes()
        _check_processes([workers])
        return advice(model_path, workers)
    return self_play(model_path, processes, per_process, seed)