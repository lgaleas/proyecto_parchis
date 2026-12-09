# backend/app/training/monitor.py
"""
Telemetría de la corrida de entrenamiento: reloj, tiempo restante y estado
que lee la web (informes/entrenamiento/estado.json, ver estado.py).

Tiempo restante: el reloj separa autojuego y evaluación. Lo que falta =
partidas pendientes / ritmo reciente de autojuego + evaluaciones pendientes
(con la prueba final) × duración media de las últimas evaluaciones. Antes
de la primera evaluación, a profundidad 0 se estima con el ritmo de
autojuego; a profundidad 1-2 no se sabe hasta medir la primera.
"""

import argparse
import math
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Callable, List, Optional

from .. import paralelo
from ..horas import ZONE
from .estado import TrainingState

SELF_PLAY, EVALUATION, FINAL_TEST, PUBLISHING = "autojuego", "evaluacion", "prueba_final", "publicando"
RATE_SMOOTHING = 0.3          # peso de la última ronda en el ritmo reciente de autojuego
RECENT_EVALUATIONS = 3        # evaluaciones con las que se estima la duración de las siguientes

OnProgress = Callable[[int, int], None]  # (pares jugados, pares en total)


@dataclass
class Clock:
    """Reloj de la corrida: separa autojuego y evaluación para estimar lo que falta."""
    start: float = field(default_factory=time.time)
    self_play: float = 0.0
    evaluation: float = 0.0
    rate: Optional[float] = None   # partidas/s de autojuego recientes (media exponencial)
    eval_times: List[float] = field(default_factory=list)

    @property
    def elapsed(self) -> float:
        return time.time() - self.start

    def round_done(self, games: int, seconds: float) -> None:
        self.self_play += seconds
        if games and seconds > 0:
            current = games / seconds
            self.rate = current if self.rate is None else RATE_SMOOTHING * current + (1 - RATE_SMOOTHING) * self.rate

    def evaluation_done(self, seconds: float, complete: bool) -> None:
        self.evaluation += seconds
        if complete:
            self.eval_times.append(seconds)

    def eval_estimate(self, args: argparse.Namespace) -> Optional[float]:
        """Segundos que tardará una evaluación; None si aún no se puede saber."""
        if self.eval_times:
            recent = self.eval_times[-RECENT_EVALUATIONS:]
            return sum(recent) / len(recent)
        if args.profundidad == 0 and self.rate:
            return 2 * args.partidas_eval / self.rate  # dos rivales, partidas parecidas al autojuego
        return None


def planned_evaluations(args: argparse.Namespace) -> int:
    """Evaluaciones durante el entrenamiento (sin la prueba final)."""
    return math.ceil(args.partidas / args.evaluar_cada)


class Monitor:
    """Escribe el estado de la corrida (lo lee la web) con el tiempo que falta."""

    def __init__(self, args: argparse.Namespace, state: TrainingState, clock: Clock):
        self.args = args
        self.state = state
        self.clock = clock
        self.total = planned_evaluations(args) + 1  # + prueba final

    def eta(self, played: int, evaluations_left: int, current_left: Optional[float] = 0.0) -> Optional[float]:
        clock = self.clock
        if current_left is None or clock.rate is None:
            return None
        per_eval = clock.eval_estimate(self.args)
        if evaluations_left and per_eval is None:
            return None
        seconds = (self.args.partidas - played) / clock.rate + evaluations_left * (per_eval or 0.0) + current_left
        return max(0.0, seconds)

    def _write(self, eta: Optional[float], **fields) -> None:
        clock = self.clock
        end = None
        if eta is not None:
            end = (datetime.now(ZONE) + timedelta(seconds=eta)).replace(tzinfo=None).isoformat(timespec="minutes")
        # Ritmo por núcleo físico equivalente (paralelo.capacity): comparable entre corridas con distintos procesos
        useful = max(1.0, paralelo.capacity(self.args.procesos))
        self.state.update(
            minutos=clock.elapsed / 60,
            segundos_autojuego=clock.self_play,
            segundos_evaluacion=clock.evaluation,
            ultima_evaluacion_segundos=clock.eval_times[-1] if clock.eval_times else None,
            ritmo_autojuego=clock.rate,
            ritmo_por_proceso=None if clock.rate is None else clock.rate / useful,
            evaluaciones_total=self.total,
            eta_segundos=eta,
            eta_fin=end,
            **fields,
        )

    def _overall_rate(self, played: int) -> Optional[float]:
        elapsed = self.clock.elapsed
        return played / elapsed if elapsed > 0 else None

    def training(self, played: int, lr: float, epsilon: float, champions: int, stale: int, evaluations: int) -> None:
        self._write(
            self.eta(played, max(0, self.total - evaluations)),
            estado="entrenando",
            fase=SELF_PLAY,
            mensaje="",
            partidas=played,
            lr=lr,
            epsilon=epsilon,
            campeones=champions,
            sin_mejora=stale,
            evaluaciones_hechas=evaluations,
            eval_hechos=None,
            eval_total=None,
            eval_etiqueta=None,
            partidas_por_s=self._overall_rate(played),
        )

    def evaluator(self, label: str, played: int, evaluations_done: int, final: bool) -> OnProgress:
        """Callback de progreso de una evaluación: proyecta lo que le falta con su propio ritmo."""
        started = time.time()
        others = 0 if final else max(0, self.total - evaluations_done - 1)
        depth = self.args.profundidad

        def report(done: int, total: int) -> None:
            elapsed = time.time() - started
            if done:
                current_left: Optional[float] = elapsed * (total - done) / done
            else:
                current_left = self.clock.eval_estimate(self.args)
            self._write(
                self.eta(played, others, current_left),
                estado="evaluando",
                fase=FINAL_TEST if final else EVALUATION,
                mensaje=f"{label}: {done}/{total} pares a profundidad {depth} (semillas nuevas)",
                partidas=played,
                eval_hechos=done,
                eval_total=total,
                eval_etiqueta=label,
                evaluaciones_hechas=evaluations_done,
                partidas_por_s=self._overall_rate(played),
            )

        return report

    def publishing(self, played: int) -> None:
        self._write(
            0.0, estado="entrenando", fase=PUBLISHING, mensaje="Publicando el campeón y dibujando los gráficos",
            partidas=played, eval_hechos=None, eval_total=None, eval_etiqueta=None,
        )

    def finished(self, stopped: bool, message: str, played: int, champions: int, stale: int) -> None:
        self._write(
            None,
            estado="detenido" if stopped else "terminado",
            fase=None,
            mensaje=message,
            partidas=played,
            campeones=champions,
            sin_mejora=stale,
            eval_hechos=None,
            eval_total=None,
            eval_etiqueta=None,
            partidas_por_s=self._overall_rate(played),
        )