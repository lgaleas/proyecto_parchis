# backend/app/training/cli.py
"""
Configuración de argumentos CLI, validación de parámetros y formateo de
consola para el entrenamiento por autojuego (app/training/train.py).

Aquí viven también las constantes de las semillas de evaluación
(EVAL_SEED_SPACE y EVAL_SEED_STRIDE): las usan train.py y
optimizer_utils.py, y este módulo no importa ninguno de los dos, así que
no hay imports circulares.
"""

import argparse
import os
from dataclasses import dataclass, field
from typing import Dict

from .. import modelos, paralelo
from ..ai.features import FEATURE_VERSION
from .estado import DEFAULT_FOLDER as DEFAULT_REPORTS
from .metricas import MetricsLog, SelfPlayStats
from .monitor import Clock
from .selfplay import HEURISTIC, Score
from .sistema import logical_cores, physical_cores

LOSSES = ("mse", "bce")
DEPTHS = (0, 1, 2)
DEVICES = ("cpu", "cuda", "auto")
DEFAULT_DESTINATION = os.path.join(modelos.CANDIDATES_DIR, "nuevo.pt")
# Semillas de evaluación: cada semilla de la corrida tiene su propio espacio de
# EVAL_SEED_SPACE; dentro, cada evaluación ocupa EVAL_SEED_STRIDE semillas (una por trozo).
EVAL_SEED_SPACE = 10**12
EVAL_SEED_STRIDE = 1_000
WARMUP_SHARE = 20


@dataclass
class Window:
    loss: float = 0.0
    grad_norm: float = 0.0
    batches: int = 0
    games: int = 0
    seconds: float = 0.0
    stats: SelfPlayStats = field(default_factory=SelfPlayStats)


def final_epsilon(args: argparse.Namespace) -> float:
    return args.epsilon if args.epsilon_final is None else args.epsilon_final


def describe_exploration(args: argparse.Namespace) -> str:
    window = "cualquier final" if args.ventana is None else f"finales a ≤ {args.ventana:g} de la mejor"
    return f"epsilon {args.epsilon:g} → {final_epsilon(args):g} ({window})"


def score_text(score: Score) -> str:
    return f"{score.rate:.1%} ± {score.margin:.1%}"


def print_banner(args: argparse.Namespace, device: object, hidden: int, log: MetricsLog) -> None:
    workers = args.procesos
    print(
        f"Dispositivo: {device} · procesos: {workers} ({paralelo.source()}; {logical_cores()} hilos, "
        f"{physical_cores()} núcleos físicos) · nice {os.nice(0)} · "
        f"capa oculta: {hidden} · rasgos v{FEATURE_VERSION} · {describe_exploration(args)} · "
        f"lambda {args.lambda_} · lr {args.lr:g} → {args.lr_final:g} (calentamiento {args.calentamiento} partidas) · "
        f"pérdida {args.perdida} · decaimiento {args.decaimiento:g} · recorte {args.recorte_grad:g} · "
        f"paciencia {args.paciencia} · evaluación a profundidad {args.profundidad} · "
        f"{args.partidas_por_tarea} partidas por tarea"
    )
    if workers > logical_cores():
        print(f"⚠ {workers} procesos con {logical_cores()} hilos: los de más no suman y cada uno ocupa su RAM")
    print(f"Partiendo de: {args.desde or 'red nueva'} · destino: {args.modelo} · copia de trabajo: {args.trabajo}")
    print(f"Métricas en {log.windows_path} y {log.evaluations_path}")


def report_window(
    log: MetricsLog, window: Window, played: int, args: argparse.Namespace, lr: float, epsilon: float, clock: Clock
) -> None:
    elapsed = clock.elapsed
    rate = window.games / window.seconds if window.seconds > 0 else None
    batches = max(window.batches, 1)
    row = {
        "partidas": played,
        "lr": lr,
        "epsilon": epsilon,
        "perdida": window.loss / batches,
        "norma_grad": window.grad_norm / batches,
        **window.stats.summary(),
        "partidas_por_s": rate,
        "partidas_por_s_total": played / elapsed if elapsed > 0 else None,
        "minutos": elapsed / 60,
    }
    log.add_window(row)
    print(
        f"partida {played}/{args.partidas}  lr={lr:.1e}  eps={epsilon:.3f}  "
        f"{args.perdida}={row['perdida']:.4f}  |g|={row['norma_grad']:.3f}  "
        f"brier i/m/f={row['brier_inicio']:.3f}/{row['brier_medio']:.3f}/{row['brier_final']:.3f}  "
        f"valor={row['valor_medio']:.2f}±{row['valor_desv']:.2f}  "
        f"ref={row['tasa_referencia']:.1%}  expl={row['tasa_exploracion']:.1%}  "
        f"sin_alinear={row['sin_alinear']}  dec/partida={row['decisiones_por_partida']:.0f}  "
        f"autojuego {rate or 0:.1f} partidas/s  {elapsed / 60:.0f} min"
    )


def evaluation_row(
    played: int, phase: str, scores: Dict[str, Score], rival: str, label: str, promoted: bool, seconds: float
) -> Dict[str, float]:
    return {
        "partidas": played,
        "fase": phase,
        "rival": label,
        "pares": scores[HEURISTIC].pairs,
        "vs_heuristica": scores[HEURISTIC].rate,
        "margen_heuristica": scores[HEURISTIC].margin,
        "vs_campeon": scores[rival].rate,
        "margen_campeon": scores[rival].margin,
        "promovido": int(promoted),
        "segundos": seconds,
    }


def check_args(parser: argparse.ArgumentParser, args: argparse.Namespace) -> argparse.Namespace:
    problem = modelos.validate_destination(args.modelo)
    if problem:
        parser.error(problem)
    if args.continuar:
        if args.desde and not modelos.same_path(args.desde, args.modelo):
            parser.error("--continuar y --desde apuntan a modelos distintos")
        args.desde = args.modelo
    if args.desde:
        if not os.path.exists(args.desde):
            parser.error(f"No existe el modelo de partida {args.desde}")
        info = modelos.inspect(args.desde)
        if not info.compatible:
            parser.error(f"{args.desde} no sirve: {info.reason}")
    if os.path.exists(args.modelo) and not (args.desde and modelos.same_path(args.desde, args.modelo)):
        parser.error(f"{args.modelo} ya existe: elige otro nombre o continúalo con --desde {args.modelo}")
    if args.partidas < 1:
        parser.error("--partidas debe ser al menos 1")
    if args.evaluar_cada < 1 or args.informe < 1:
        parser.error("--evaluar-cada e --informe deben ser al menos 1")
    if not 0 <= args.epsilon <= 1 or not 0 <= final_epsilon(args) <= 1:
        parser.error("--epsilon y --epsilon-final deben estar entre 0 y 1")
    if args.ventana is not None and args.ventana <= 0:
        parser.error("--ventana-exploracion debe ser mayor que 0")
    if args.partidas_eval < 2:
        parser.error("--partidas-eval debe ser al menos 2 (se juegan en pares)")
    if args.decaimiento < 0 or args.recorte_grad < 0 or args.paciencia < 0:
        parser.error("--decaimiento, --recorte-grad y --paciencia no pueden ser negativos")
    if not 1 <= args.procesos < EVAL_SEED_STRIDE:
        parser.error(f"--procesos debe estar entre 1 y {EVAL_SEED_STRIDE - 1}")
    if args.calentamiento is None:
        args.calentamiento = args.partidas // WARMUP_SHARE if args.desde else 0
    if args.calentamiento < 0:
        parser.error("--calentamiento no puede ser negativo")
    return args


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Entrena la IA de parchís por autojuego (sobre una copia temporal)")
    parser.add_argument("--partidas", type=int, default=100000)
    parser.add_argument("--modelo", default=DEFAULT_DESTINATION, help="destino del campeón")
    parser.add_argument("--desde", default=None, help="modelo de partida (se copia; el original no se toca)")
    parser.add_argument("--continuar", action="store_true", help="atajo de --desde igual al destino")
    parser.add_argument("--oculta", type=int, default=256, help="neuronas por capa (se ignora con --desde)")
    parser.add_argument("--lr", type=float, default=1e-3)
    parser.add_argument("--lr-final", dest="lr_final", type=float, default=1e-5)
    parser.add_argument("--calentamiento", type=int, default=None)
    parser.add_argument("--lambda", dest="lambda_", type=float, default=0.7)
    parser.add_argument("--perdida", choices=LOSSES, default="bce")
    parser.add_argument("--decaimiento", type=float, default=0.0)
    parser.add_argument("--recorte-grad", dest="recorte_grad", type=float, default=1.0)
    parser.add_argument("--paciencia", type=int, default=0)
    parser.add_argument("--epsilon", type=float, default=0.0)
    parser.add_argument("--epsilon-final", dest="epsilon_final", type=float, default=None)
    parser.add_argument("--ventana-exploracion", dest="ventana", type=float, default=None)
    parser.add_argument("--lote", type=int, default=64)
    parser.add_argument("--informe", type=int, default=5000)
    parser.add_argument("--evaluar-cada", dest="evaluar_cada", type=int, default=20000)
    parser.add_argument("--partidas-eval", dest="partidas_eval", type=int, default=1000)
    parser.add_argument("--profundidad", type=int, choices=DEPTHS, default=0)
    parser.add_argument("--informes", default=DEFAULT_REPORTS)
    parser.add_argument("--procesos", type=int, default=paralelo.processes())
    parser.add_argument("--partidas-por-tarea", dest="partidas_por_tarea", type=int, default=16)
    parser.add_argument("--semilla", type=int, default=0)
    parser.add_argument("--dispositivo", choices=DEVICES, default="cpu")
    return parser


def parse_cli_args() -> argparse.Namespace:
    parser = build_parser()
    return check_args(parser, parser.parse_args())