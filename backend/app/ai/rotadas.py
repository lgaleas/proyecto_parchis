# backend/app/ai/rotadas.py
"""
Rotar dados con gemas: lo que vale TIRAR cuando quien tira puede rotar las
tiradas malas. Una sola fuente para la guía de dados (antes de tu tirada)
y para la búsqueda de la IA (tus tiradas futuras al elegir jugada).

Parada óptima con k gemas:

    R_0 = media de las 36 tiradas
    R_k = media de: v(d) si te la quedas, o R_{k-1} − c_k si la rotas

c_k = lo que vale guardar la gema cuando te quedan k: calibrado con tus
partidas (ai/gemas.py) o, sin calibrar, el precio fijo rotate_margin(k).
Con k gemas se rota la tirada d si v(d) ≤ R_{k-1} − c_k, es decir, si
pierde frente a la media al menos

    umbral_k = c_k − (R_{k-1} − media)        (nunca menos de MIN_MARGIN)

Solo se cuenta con TUS gemas (Gems). Las del rival no se ven, y tus
estadísticas (fichas expuestas) dicen que tus rivales comen lo que
permiten unos dados justos: su tirada siempre vale la media.
"""

from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Sequence, Tuple

from ..engine.state import GameState
from .features import DICE_OUTCOMES

# Precio fijo de una gema: BASE_MARGIN + SCARCITY_MARGIN / rotadas que te quedan (2 -> 3 puntos, 1 -> 5 puntos)
BASE_MARGIN = 0.01
SCARCITY_MARGIN = 0.04
MIN_MARGIN = 0.005  # nunca se gasta una gema en una tirada que pierde menos de medio punto

Dice = Tuple[int, int]  # (menor, mayor): una de las 21 tiradas distintas
GemCosts = Callable[[GameState, str, int], Tuple[float, ...]]  # (partida, jugador, gemas) -> c_1..c_k


def roll_average(values: Dict[Dice, float]) -> float:
    """Media sobre las 36 tiradas (los dobles pesan 1/36 y el resto 2/36)."""
    return sum(weight * values[(d1, d2)] for d1, d2, weight in DICE_OUTCOMES) / 36


def rotate_margin(rotations_left: int) -> float:
    """Precio fijo de una gema cuando te quedan `rotations_left` (no sabe cuánto falta de partida)."""
    if rotations_left < 1:
        raise ValueError("Ya no quedan rotadas que recomendar")
    return BASE_MARGIN + SCARCITY_MARGIN / rotations_left


def fixed_costs(game: GameState, player: str, rotations_left: int) -> Tuple[float, ...]:
    """Sin calibrar: precio fijo según las gemas que quedan."""
    return tuple(rotate_margin(k) for k in range(1, rotations_left + 1))


def rotation_plan(values: Dict[Dice, float], costs: Sequence[float]) -> Tuple[Tuple[float, ...], float]:
    """
    Parada óptima de las rotadas, con `values` desde quien tira y
    costs[k − 1] = lo que vale guardar la gema cuando le quedan k.
    Devuelve (umbrales, R): umbrales[k - 1] = pérdida frente a la media a
    partir de la cual se rota con k rotadas; R = lo que vale tirar contando
    con todas sus rotadas (menos lo que cuestan las gemas).
    """
    if not costs:
        raise ValueError("Ya no quedan rotadas que recomendar")
    expected = roll_average(values)
    reroll = expected  # R_0: volver a tirar sin más rotadas
    thresholds: List[float] = []
    for cost in costs:
        threshold = max(MIN_MARGIN, cost - (reroll - expected))
        thresholds.append(threshold)
        reroll = sum(
            weight * (reroll - cost if values[(d1, d2)] - expected <= -threshold else values[(d1, d2)])
            for d1, d2, weight in DICE_OUTCOMES
        ) / 36
    return tuple(thresholds), reroll


@dataclass(frozen=True)
class Rotations:
    """Las gemas de un jugador con precio ya fijado: costs[k − 1] = lo que vale guardar la gema si le quedan k."""
    player: str
    costs: Tuple[float, ...]


@dataclass(frozen=True)
class Gems:
    """
    Lo que sabes al decidir: de quién son las gemas, cuántas quedan y cómo
    se les pone precio. Es parte de la clave con la que la IA recuerda un
    análisis: si cambian, se vuelve a analizar.
    """
    player: str
    left: int
    price: GemCosts = fixed_costs

    def at(self, game: GameState) -> Optional[Rotations]:
        """
        Las gemas con precio en esta posición; None si no queda ninguna. El
        precio se fija UNA vez por análisis (al empezar a decidir la tirada):
        así el plan no cambia al jugarla paso a paso.
        """
        if self.left < 1:
            return None
        return Rotations(self.player, tuple(self.price(game, self.player, self.left)))


def expected_roll(
    values: Dict[Dice, float], roller: str, perspective: str, rotations: Optional[Rotations] = None,
) -> float:
    """
    Lo que vale para `perspective` que `roller` tire ahora, con `values`
    desde `perspective`: la media de las 36 o, si quien tira es el dueño de
    las gemas, contando con que rotará las tiradas que no le compensan.
    """
    if rotations is None or roller != rotations.player:
        return roll_average(values)
    if perspective == rotations.player:
        return rotation_plan(values, rotations.costs)[1]
    owner_view = {dice: 1.0 - value for dice, value in values.items()}
    return 1.0 - rotation_plan(owner_view, rotations.costs)[1]