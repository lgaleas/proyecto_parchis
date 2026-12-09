# backend/app/training/metricas.py
import csv
import math
import os
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence

PHASES = 3
PHASE_NAMES = ("inicio", "medio", "final")
NAN = float("nan")


@dataclass
class SelfPlayStats:
    games: int = 0
    finished: int = 0
    reference_wins: int = 0
    decisions: int = 0
    explored: int = 0
    unaligned: int = 0
    value_count: int = 0
    value_sum: float = 0.0
    value_square_sum: float = 0.0
    squared_error: List[float] = field(default_factory=lambda: [0.0] * PHASES)
    phase_count: List[int] = field(default_factory=lambda: [0] * PHASES)

    def record_game(self, values: Sequence[float], outcome: Optional[float], explored: int, aligned: bool) -> None:
        self.games += 1
        self.decisions += len(values)
        self.explored += explored
        self.unaligned += int(not aligned)
        self.value_count += len(values)
        self.value_sum += sum(values)
        self.value_square_sum += sum(v * v for v in values)
        if outcome is None or not values:
            return
        self.finished += 1
        self.reference_wins += int(outcome == 1.0)
        total = len(values)
        for step, value in enumerate(values):
            phase = step * PHASES // total
            self.squared_error[phase] += (value - outcome) ** 2
            self.phase_count[phase] += 1

    def merge(self, other: "SelfPlayStats") -> None:
        self.games += other.games
        self.finished += other.finished
        self.reference_wins += other.reference_wins
        self.decisions += other.decisions
        self.explored += other.explored
        self.unaligned += other.unaligned
        self.value_count += other.value_count
        self.value_sum += other.value_sum
        self.value_square_sum += other.value_square_sum
        for phase in range(PHASES):
            self.squared_error[phase] += other.squared_error[phase]
            self.phase_count[phase] += other.phase_count[phase]

    def summary(self) -> Dict[str, float]:
        row = {
            f"brier_{name}": self.squared_error[phase] / self.phase_count[phase] if self.phase_count[phase] else NAN
            for phase, name in enumerate(PHASE_NAMES)
        }
        mean = self.value_sum / self.value_count if self.value_count else NAN
        variance = max(0.0, self.value_square_sum / self.value_count - mean * mean) if self.value_count else NAN
        row.update(
            valor_medio=mean,
            valor_desv=math.sqrt(variance) if self.value_count else NAN,
            tasa_referencia=self.reference_wins / self.finished if self.finished else NAN,
            tasa_exploracion=self.explored / self.decisions if self.decisions else NAN,
            decisiones_por_partida=self.decisions / self.games if self.games else NAN,
            sin_terminar=self.games - self.finished,
            sin_alinear=self.unaligned,
        )
        return row


def _clean(row: Dict[str, float]) -> Dict[str, float]:
    return {key: None if isinstance(value, float) and math.isnan(value) else value for key, value in row.items()}


def _column(rows: Sequence[Dict[str, float]], key: str) -> List[float]:
    return [NAN if row[key] is None else row[key] for row in rows]


class MetricsLog:
    def __init__(self, folder: str, stem: str):
        os.makedirs(folder, exist_ok=True)
        self.folder = folder
        self.stem = stem
        self.stamp = time.strftime("%Y%m%d_%H%M%S")
        self.windows_path = os.path.join(folder, f"{stem}_ventanas_{self.stamp}.csv")
        self.evaluations_path = os.path.join(folder, f"{stem}_evaluaciones_{self.stamp}.csv")
        self.windows: List[Dict[str, float]] = []
        self.evaluations: List[Dict[str, float]] = []

    def add_window(self, row: Dict[str, float]) -> None:
        self._append(self.windows_path, self.windows, row)

    def add_evaluation(self, row: Dict[str, float]) -> None:
        self._append(self.evaluations_path, self.evaluations, row)

    def draw(self) -> List[str]:
        from matplotlib.figure import Figure

        paths = []
        if self.windows:
            figure = Figure(figsize=(14, 9), layout="constrained")
            self._learning(figure)
            paths.append(self._save(figure, "aprendizaje"))
        if any(row["fase"] == "entrenamiento" for row in self.evaluations):
            figure = Figure(figsize=(12, 5.5), layout="constrained")
            self._evaluation(figure)
            paths.append(self._save(figure, "evaluacion"))
        return paths

    def _append(self, path: str, rows: List[Dict[str, float]], row: Dict[str, float]) -> None:
        clean = _clean(row)
        is_new = not os.path.exists(path)
        with open(path, "a", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(clean))
            if is_new:
                writer.writeheader()
            writer.writerow(clean)
        rows.append(clean)

    def _save(self, figure, name: str) -> str:
        path = os.path.join(self.folder, f"{self.stem}_{name}_{self.stamp}.png")
        figure.savefig(path, dpi=120)
        return path

    def _learning(self, figure) -> None:
        loss_ax, brier_ax, value_ax, rate_ax = figure.subplots(2, 2).flat
        games = _column(self.windows, "partidas")

        loss_ax.plot(games, _column(self.windows, "perdida"), color="#1E88E5")
        loss_ax.set_title("Pérdida contra los objetivos TD (no mide fuerza)")

        for name in PHASE_NAMES:
            brier_ax.plot(games, _column(self.windows, f"brier_{name}"), label=name)
        brier_ax.axhline(0.25, color="black", linestyle="--", linewidth=1, label="predecir siempre 50%")
        brier_ax.set_title("Brier de la red contra el resultado real (partidas nuevas)")
        brier_ax.legend()

        mean = _column(self.windows, "valor_medio")
        spread = _column(self.windows, "valor_desv")
        value_ax.plot(games, mean, color="#2E7D32")
        value_ax.fill_between(games, [m - s for m, s in zip(mean, spread)], [m + s for m, s in zip(mean, spread)],
                              color="#2E7D32", alpha=0.2)
        value_ax.set_ylim(0, 1)
        value_ax.set_title("Valor predicho: media ± desviación (desviación a 0 = colapso)")

        rate_ax.plot(games, [v * 100 for v in _column(self.windows, "tasa_referencia")], label="gana el color de referencia")
        rate_ax.plot(games, [v * 100 for v in _column(self.windows, "tasa_exploracion")], label="decisiones exploradas")
        rate_ax.axhline(50, color="black", linestyle="--", linewidth=1)
        rate_ax.set_ylabel("%")
        rate_ax.set_title("Simetría de colores y exploración")
        rate_ax.legend()

        for ax in (loss_ax, brier_ax, value_ax, rate_ax):
            ax.set_xlabel("Partidas de autojuego")

    def _evaluation(self, figure) -> None:
        ax = figure.subplots()
        rows = [row for row in self.evaluations if row["fase"] == "entrenamiento"]
        games = _column(rows, "partidas")
        for key, label in (("vs_heuristica", "contra la heurística"), ("vs_campeon", "contra el campeón")):
            ax.errorbar(games, [row[key] * 100 for row in rows],
                        yerr=[row[f"margen_{key[3:]}"] * 100 for row in rows],
                        marker="o", capsize=3, label=label)
        promoted = [row for row in rows if row["promovido"]]
        ax.scatter(_column(promoted, "partidas"), [row["vs_campeon"] * 100 for row in promoted],
                   marker="*", s=220, color="#FDD835", edgecolor="black", zorder=3, label="nuevo campeón")
        ax.axhline(50, color="black", linestyle="--", linewidth=1)
        ax.set_xlabel("Partidas de autojuego")
        ax.set_ylabel("% de victorias por pares (barra = margen al 95%)")
        ax.set_title("Evaluación (semillas nuevas en cada evaluación)")
        ax.legend()