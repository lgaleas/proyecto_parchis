# backend/app/ai/dice_guide.py
"""
Guía de dados para ANTES de tirar. En el juego real se pueden rotar los
dados con gemas; esto no lo decide la IA, solo te dice qué hacer.

Todo sale de Agent.dice_values (lo que vale cada tirada si la juegas
entera de la mejor forma) y de rotadas.rotation_plan (la parada óptima
con tus gemas, la misma que usa la búsqueda para tus tiradas futuras).
Quién da el precio de cada gema lo decide quien llama (GemCosts):
calibrado con tus partidas (ai/gemas.py) o fijo.

Cuántas rotadas quieres gastar como máximo lo eliges tú al crear la
partida (cualquier número >= 0; 0 = sin guía).

Con solo unos segundos para decidir, todo se resume en UNA regla:
"quédate si sale algún 5, suma 5 o dobles" o "rota si sale 1-2 o 3-4",
la que se diga con menos palabras.

- número que buscar: la cara cuyas tiradas valen más de media;
- dobles: si de media te dejan peor, se avisa y se dice por qué
  (tercer doble o romper tu bloqueo).
"""

from dataclasses import dataclass
from typing import Callable, Dict, FrozenSet, List, Optional, Tuple

from ..engine.engine import DIE_FACES, MAX_CONSECUTIVE_DOUBLES
from ..engine.rules import is_blockade
from ..engine.state import GameState
from .agent import Agent
from .features import DICE_OUTCOMES
from .rotadas import Dice, GemCosts, fixed_costs, roll_average, rotation_plan

AVOID_DOUBLES = 0.01  # avisar si los dobles valen de media 1 punto menos que tirar
MIN_GROUP = 2         # un grupo ("suma 5") solo compensa si nombra al menos dos tiradas

THIRD_DOUBLE, BLOCKADE, DOUBLES = "tercer_doble", "bloqueo", "dobles"
FACE, SUM, ROLL = "cara", "suma", "tirada"  # tipos de grupo (DOUBLES también lo es)
KEEP, ROTATE = "quedarse", "rotar"
WEIGHTS: Dict[Dice, int] = {(d1, d2): w for d1, d2, w in DICE_OUTCOMES}


@dataclass(frozen=True)
class RollValue:
    dice: Dice
    win_probability: float
    gain: float   # frente a la media de tirar
    rotate: bool  # te quita lo bastante como para gastar una gema


@dataclass(frozen=True)
class FaceValue:
    face: int
    win_probability: float  # media de las tiradas con al menos ese número
    gain: float


@dataclass(frozen=True)
class DiceGroup:
    """Tiradas que se nombran juntas: "algún 5", "suma 7", "dobles" o una suelta ("4-6")."""
    kind: str                # FACE, SUM, DOUBLES o ROLL
    dice: FrozenSet[Dice]
    value: Optional[int] = None  # la cara o la suma


@dataclass(frozen=True)
class DiceRule:
    action: str                     # KEEP o ROTATE
    groups: Tuple[DiceGroup, ...]   # de la mejor a la peor si KEEP, de la peor a la mejor si ROTATE


@dataclass(frozen=True)
class DiceGuide:
    expected: float
    with_rotations: float         # lo que vale tirar contando con tus rotadas (R_k)
    margin: float                 # umbral con las rotadas que te quedan
    thresholds: Tuple[float, ...]  # thresholds[k - 1] = umbral si te quedaran k rotadas
    rolls: Tuple[RollValue, ...]  # de mejor a peor
    faces: Tuple[FaceValue, ...]  # de mejor a peor
    doubles_gain: float
    avoid_doubles: Optional[str]  # THIRD_DOUBLE, BLOCKADE, DOUBLES o None
    rule: Optional[DiceRule]      # None: ninguna tirada merece una gema


def _mean(values: Dict[Dice, float], test: Callable[[Dice], bool]) -> float:
    chosen = [dice for dice in WEIGHTS if test(dice)]
    return sum(WEIGHTS[d] * values[d] for d in chosen) / sum(WEIGHTS[d] for d in chosen)


def _named_groups() -> Tuple[DiceGroup, ...]:
    doubles = DiceGroup(DOUBLES, frozenset(d for d in WEIGHTS if d[0] == d[1]))
    faces = [DiceGroup(FACE, frozenset(d for d in WEIGHTS if f in d), f) for f in DIE_FACES]
    sums = [DiceGroup(SUM, frozenset(d for d in WEIGHTS if sum(d) == s), s) for s in range(2, 13)]
    return tuple(g for g in (doubles, *faces, *sums) if len(g.dice) >= MIN_GROUP)


NAMED_GROUPS = _named_groups()


def summarize(target: FrozenSet[Dice]) -> List[DiceGroup]:
    """
    Nombra un conjunto de tiradas con pocas palabras: primero los grupos que
    caben enteros y más tiradas nuevas cubren; lo que quede, suelto.
    """
    fits = [g for g in NAMED_GROUPS if g.dice <= target]
    left, chosen = set(target), []
    while fits:
        best = max(fits, key=lambda g: len(g.dice & left))
        if len(best.dice & left) < MIN_GROUP:
            break
        chosen.append(best)
        left -= best.dice
    return chosen + [DiceGroup(ROLL, frozenset({d})) for d in sorted(left)]


def rotation_rule(values: Dict[Dice, float], rotate: FrozenSet[Dice]) -> Optional[DiceRule]:
    """La regla más corta: "quédate si…" o "rota si…". None si no hay nada que rotar."""
    if not rotate:
        return None

    def ordered(groups: List[DiceGroup], best_first: bool) -> Tuple[DiceGroup, ...]:
        return tuple(sorted(groups, key=lambda g: _mean(values, g.dice.__contains__), reverse=best_first))

    keep = frozenset(WEIGHTS) - rotate
    rules = (
        DiceRule(KEEP, ordered(summarize(keep), best_first=True)),
        DiceRule(ROTATE, ordered(summarize(rotate), best_first=False)),
    )
    return min(rules, key=lambda r: len(r.groups))  # a igual longitud, "quédate si"


def doubles_warning(game: GameState, player: str, gain: float) -> Optional[str]:
    """Por qué evitar dobles (None si no te perjudican)."""
    if gain > -AVOID_DOUBLES:
        return None
    if game.consecutive_doubles == MAX_CONSECUTIVE_DOUBLES - 1:
        return THIRD_DOUBLE
    pieces = game.all_pieces()
    if any(is_blockade(p.position, pieces) for p in game.player_pieces(player)):
        return BLOCKADE
    return DOUBLES


def dice_guide(
    agent: Agent, game: GameState, player: str, depth: int = 1, *,
    rotations_left: int, costs: GemCosts = fixed_costs,
) -> DiceGuide:
    """Qué tiradas y qué números le convienen a `player`, al que le toca tirar."""
    if game.is_game_over or game.current_player != player:
        raise ValueError("La guía de dados es para quien va a tirar")

    values = agent.dice_values(game, player, depth)
    thresholds, with_rotations = rotation_plan(values, costs(game, player, rotations_left))
    margin = thresholds[-1]
    expected = roll_average(values)
    rolls = sorted(
        (RollValue(dice, value, value - expected, value - expected <= -margin) for dice, value in values.items()),
        key=lambda r: r.win_probability,
        reverse=True,
    )
    faces = sorted(
        (FaceValue(face, mean, mean - expected)
         for face, mean in ((f, _mean(values, lambda d, f=f: f in d)) for f in DIE_FACES)),
        key=lambda f: f.win_probability,
        reverse=True,
    )
    doubles_gain = _mean(values, lambda d: d[0] == d[1]) - expected
    return DiceGuide(
        expected=expected,
        with_rotations=with_rotations,
        margin=margin,
        thresholds=thresholds,
        rolls=tuple(rolls),
        faces=tuple(faces),
        doubles_gain=doubles_gain,
        avoid_doubles=doubles_warning(game, player, doubles_gain),
        rule=rotation_rule(values, frozenset(r.dice for r in rolls if r.rotate)),
    )