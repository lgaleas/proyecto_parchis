# backend/app/training/train.py
import argparse
import os
import shutil
import signal
import tempfile
import time
import zlib
from itertools import count
from multiprocessing import get_context
from multiprocessing.pool import Pool
from typing import Dict, Optional, Tuple

import torch

from .. import modelos, paralelo
from ..ai.model import ValueNet, load_model, resolve_device, save_model
from .cli import EVAL_SEED_STRIDE, Window, evaluation_row, parse_cli_args, print_banner, report_window, score_text
from .estado import TrainingState
from .metricas import MetricsLog
from .monitor import Clock, Monitor, planned_evaluations
from .optimizer_utils import evaluation_seed, exploration, fit, learning_rate, split
from .selfplay import (
    CHAMPION,
    HEURISTIC,
    REFERENCE_RIVAL,
    Score,
    Weights,
    evaluation_task,
    model_weights,
    score_of,
    self_play_task,
)

TRAINING_PHASE, FINAL_PHASE = "entrenamiento", "final"
ORIGIN_FILE, CHAMPION_FILE, LAST_FILE = "origen.pt", "campeon.pt", "ultimo.pt"

FINAL_INDEX = 10**8
SELF_PLAY_STRIDE = 1_000_003
SALT_STRIDE = 100_000_007
SALT_RANGE = 1_000_000
EVAL_CHUNKS_PER_PROCESS = 4


class StopRequest:
    def __init__(self):
        self.requested = False
        signal.signal(signal.SIGTERM, self._handle)
        signal.signal(signal.SIGINT, self._handle)

    def _handle(self, signum, _frame) -> None:
        if self.requested and signum == signal.SIGINT:
            raise KeyboardInterrupt
        self.requested = True


def work_file(args: argparse.Namespace, name: str) -> str:
    return os.path.join(args.trabajo, name)


def evaluate(
    pool: Pool,
    weights: Weights,
    rivals: Dict[str, Optional[Weights]],
    args: argparse.Namespace,
    seed: int,
    on_progress=None,
    stop: Optional[StopRequest] = None,
) -> Optional[Dict[str, Score]]:
    pairs = max(1, args.partidas_eval // 2)
    parts = split(pairs, min(EVAL_SEED_STRIDE - 1, args.procesos * EVAL_CHUNKS_PER_PROCESS))
    total = pairs * len(rivals)
    done = 0
    if on_progress is not None:
        on_progress(0, total)
    results: Dict[str, Score] = {}

    for name, rival in rivals.items():
        tasks = [(weights, name, n, seed + i, rival, args.profundidad) for i, n in enumerate(parts)]
        scores = []
        for part in pool.imap_unordered(evaluation_task, tasks):
            scores.extend(part)
            done += len(part)
            if on_progress is not None:
                on_progress(done, total)
            if stop is not None and stop.requested:
                return None
        results[name] = score_of(scores)
    return results


def is_promotion(score: Score) -> bool:
    return score.rate - score.margin > 0.5


def initial_model(args: argparse.Namespace, device: torch.device) -> ValueNet:
    if not args.desde:
        return ValueNet(args.oculta).to(device).train()
    origin = work_file(args, ORIGIN_FILE)
    modelos.atomic_copy(args.desde, origin)
    try:
        return load_model(origin, str(device)).train()
    except ValueError as exc:
        raise SystemExit(f"{exc}\nEntrena de cero o parte de otro modelo.") from exc


def self_play_start(args: argparse.Namespace, weights: Weights) -> int:
    salt = 0
    if args.desde:
        salt = zlib.crc32(b"".join(array.tobytes() for array in weights.values())) % SALT_RANGE
    return args.semilla * SELF_PLAY_STRIDE + salt * SALT_STRIDE


def checkpoint(
    pool: Pool, model: ValueNet, champion: Weights, args: argparse.Namespace,
    index: int, played: int, log: MetricsLog, monitor: Monitor, stop: StopRequest
) -> Tuple[Weights, bool, bool]:
    started = time.time()
    label = f"Evaluación #{index + 1} de {planned_evaluations(args)}"
    weights = model_weights(model)
    scores = evaluate(
        pool, weights, {HEURISTIC: None, CHAMPION: champion}, args, evaluation_seed(args, index),
        monitor.evaluator(label, played, index, final=False), stop,
    )
    seconds = time.time() - started
    save_model(model, work_file(args, LAST_FILE))
    monitor.clock.evaluation_done(seconds, complete=scores is not None)

    if scores is None:
        print(f"  {label} cortada a mitad: se pidió detener")
        return champion, False, True

    improved = is_promotion(scores[CHAMPION])
    if improved:
        save_model(model, work_file(args, CHAMPION_FILE))
        champion = weights

    log.add_evaluation(evaluation_row(played, TRAINING_PHASE, scores, CHAMPION, "campeon", improved, seconds))
    print(
        f"  {label} ({seconds:.0f}s, prof {args.profundidad}, {scores[HEURISTIC].pairs} pares): "
        f"vs heurística {score_text(scores[HEURISTIC])} · vs campeón {score_text(scores[CHAMPION])}"
        + ("  → nuevo campeón" if improved else "")
    )
    return champion, improved, False


def final_test(
    pool: Pool, champion: Weights, baseline: Weights, args: argparse.Namespace,
    played: int, log: MetricsLog, monitor: Monitor, stop: StopRequest
) -> Optional[bool]:
    started = time.time()
    scores = evaluate(
        pool, champion, {HEURISTIC: None, REFERENCE_RIVAL: baseline}, args, evaluation_seed(args, FINAL_INDEX),
        monitor.evaluator("Prueba final", played, planned_evaluations(args), final=True), stop,
    )
    seconds = time.time() - started
    monitor.clock.evaluation_done(seconds, complete=scores is not None)

    if scores is None:
        print("Prueba final cortada a mitad: se pidió detener")
        return None

    log.add_evaluation(evaluation_row(played, FINAL_PHASE, scores, REFERENCE_RIVAL, "inicial", False, seconds))
    reference = scores[REFERENCE_RIVAL]
    origin = f"el modelo de partida ({args.desde})" if args.desde else "la red inicial"
    worse = reference.rate + reference.margin < 0.5
    if reference.rate - reference.margin > 0.5:
        verdict = "la corrida mejoró"
    elif worse:
        verdict = "la corrida EMPEORÓ"
    else:
        verdict = "sin diferencia demostrable"

    print(
        f"prueba final con semillas reservadas ({reference.pairs} pares, prof {args.profundidad}, {seconds:.0f}s): "
        f"vs heurística {score_text(scores[HEURISTIC])} · vs {origin} {score_text(reference)} → {verdict}"
    )
    return worse


def publish(args: argparse.Namespace, promoted: bool, worse: bool) -> Tuple[str, bool]:
    champion = work_file(args, CHAMPION_FILE)
    if not promoted or not os.path.exists(champion):
        return f"Ningún candidato superó al punto de partida: {args.modelo} no se toca", True
    if worse:
        return f"La prueba final dice que empeoró: {args.modelo} no se toca (el candidato queda en {champion})", False
    previous = modelos.backup(args.modelo) if os.path.exists(args.modelo) else None
    modelos.atomic_copy(champion, args.modelo)
    return f"Campeón guardado en {args.modelo}" + (f" (copia del anterior en {previous})" if previous else ""), True


def train(args: argparse.Namespace, log: MetricsLog, state: TrainingState, stop: StopRequest) -> None:
    torch.set_num_threads(1)
    torch.manual_seed(args.semilla)
    device = resolve_device(args.dispositivo)
    model = initial_model(args, device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=args.decaimiento)
    workers = args.procesos
    champion = model_weights(model)
    baseline = champion
    seeds = count(self_play_start(args, champion))
    clock = Clock()
    monitor = Monitor(args, state, clock)
    print_banner(args, device, model.hidden, log)

    played = champions = stale = evaluations = 0
    next_report, next_evaluation = args.informe, args.evaluar_cada
    window = Window()
    reason = ""
    monitor.training(0, learning_rate(args, 0), exploration(args, 0).epsilon, 0, 0, 0)

    with get_context("spawn").Pool(workers, initializer=paralelo.init_child) as pool:
        while played < args.partidas and not stop.requested:
            lr = learning_rate(args, played)
            explore = exploration(args, played)
            for group in optimizer.param_groups:
                group["lr"] = lr

            weights = model_weights(model)
            chunks = split(min(workers * args.partidas_por_tarea, args.partidas - played), workers)
            tasks = [(weights, next(seeds), n, explore, args.lambda_) for n in chunks]

            round_started = time.time()
            for result in pool.imap_unordered(self_play_task, tasks):
                if len(result.labels):
                    loss, norm = fit(
                        model, optimizer, result.features, result.labels, args.lote, args.perdida, args.recorte_grad,
                    )
                    window.loss += loss
                    window.grad_norm += norm
                    window.batches += 1
                window.stats.merge(result.stats)

            seconds = time.time() - round_started
            games = sum(chunks)
            clock.round_done(games, seconds)
            window.games += games
            window.seconds += seconds
            played += games

            if played >= next_report or played == args.partidas:
                report_window(log, window, played, args, lr, explore.epsilon, clock)
                next_report = (played // args.informe + 1) * args.informe
                window = Window()

            if played >= next_evaluation or played == args.partidas:
                champion, improved, aborted = checkpoint(
                    pool, model, champion, args, evaluations, played, log, monitor, stop,
                )
                if aborted:
                    break
                evaluations += 1
                champions += int(improved)
                stale = 0 if improved else stale + 1
                next_evaluation = (played // args.evaluar_cada + 1) * args.evaluar_cada
                if args.paciencia and stale >= args.paciencia:
                    reason = f"Parada temprana: {stale} evaluaciones seguidas sin nuevo campeón"
                    print(reason)
                    monitor.training(played, lr, explore.epsilon, champions, stale, evaluations)
                    break

            monitor.training(played, lr, explore.epsilon, champions, stale, evaluations)

        worse = None if stop.requested else final_test(pool, champion, baseline, args, played, log, monitor, stop)
        monitor.publishing(played)
        if worse is None:
            reason = reason or "Detenido"
            save_model(model, work_file(args, LAST_FILE))
            published, clean = publish(args, champions > 0, worse=False)[0], False
        else:
            published, clean = publish(args, champions > 0, worse)

    print(published)
    for path in log.draw():
        print(f"Gráfico: {path}")
    if clean:
        shutil.rmtree(args.trabajo, ignore_errors=True)
    else:
        print(f"Copia de trabajo conservada en {args.trabajo} (se borra desde la web: DELETE /entrenamiento)")

    print(
        f"Tiempo: {clock.elapsed / 60:.0f} min ({clock.self_play / 60:.0f} de autojuego, "
        f"{clock.evaluation / 60:.0f} de evaluaciones)"
    )
    monitor.finished(stop.requested, " · ".join(part for part in (reason, published) if part), played, champions, stale)


def run(args: argparse.Namespace) -> None:
    paralelo.lower_priority(paralelo.TRAINING_NICE, group=True)
    stem = os.path.splitext(os.path.basename(args.modelo))[0]
    os.makedirs(modelos.WORK_DIR, exist_ok=True)
    args.trabajo = tempfile.mkdtemp(prefix=f"{stem}_{time.strftime('%Y%m%d_%H%M%S')}_", dir=modelos.WORK_DIR)
    log = MetricsLog(args.informes, stem)
    state = TrainingState(args.informes, log, vars(args))
    state.update()
    stop = StopRequest()
    try:
        train(args, log, state, stop)
    except KeyboardInterrupt:
        state.update(
            estado="detenido", fase=None, eta_segundos=None, eta_fin=None,
            mensaje=f"Interrumpido a la fuerza: nada publicado (copia en {args.trabajo})",
        )
        raise
    except SystemExit as exc:
        state.update(estado="error", fase=None, eta_segundos=None, eta_fin=None, mensaje=str(exc.code))
        raise
    except Exception as exc:
        state.update(
            estado="error", fase=None, eta_segundos=None, eta_fin=None,
            mensaje=f"{type(exc).__name__}: {exc} (nada publicado)",
        )
        raise


def main() -> None:
    run(parse_cli_args())


if __name__ == "__main__":
    main()