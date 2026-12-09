# backend/app/estadisticas/metricas.py
"""
Cuentas sobre los registros de datos.py. Las usa la API (api/informes.py)
Aquí no se formatea nada: son números, y las probabilidades, suertes,
ventajas y errores van como fracción (0.031 = 3,1 puntos).

Alertas (⚠): con tantas cuentas a la vez, alguna sale extrema por puro
azar si hay pocas tiradas. Por eso solo se marcan con muestras grandes.

Vigilancia de las gemas del rival (no se ven, solo sus efectos):
- fichas expuestas: ¿te comen más de lo previsto con dados justos? En
  total y en cada bote (la gente rota más cuando hay más en juego);
- suerte de cada lado por partida con su margen: con dados justos es 0 de
  media. La suerte PURA (sin el efecto de cuántos dobles salen y sin tus
  rotadas) separa las dos causas posibles: si solo la suerte total se sale
  del azar, la causa es la frecuencia de dobles de la app; si la pura del
  rival es positiva y fuera del margen, el rival elige qué tiradas se queda;
- suerte pura del rival por bote: si sube con el bote, rota más cuando hay
  más en juego.
"""

import math
from collections import Counter
from typing import Callable, Dict, List, NamedTuple, Optional, Sequence, Tuple, TypeVar

from ..reportes import LANE_GROUPS, mean_margin, proportion_margin, wilson
from .datos import Game, Roll, average

ALERT_Z = 3.0          # |z| > 3: prácticamente imposible por azar...
MIN_ALERT_ROLLS = 300  # ...pero solo se marca con al menos estas tiradas
MIN_BAND_ROLLS = 30    # tramos de suerte con menos tiradas no se marcan
CHI2_LIMIT = 11.07     # 5 grados de libertad al 95%
FACES = range(1, 7)
SUMS = range(2, 13)
FACE_RATE = 1 / 6
DOUBLE_RATE = 1 / 6
FIVE_RATE = 11 / 36    # algún 5 en un dado
EXIT_RATE = 15 / 36    # algún 5 o suma 5: se puede sacar ficha
EXPECTED_SUM = 7.0
SUM_VARIANCE = 35 / 6
SIDES = ((True, "Tú"), (False, "Rivales"))
# (nombre, si la tirada lo cumple, probabilidad con dados justos)
DICE_EVENTS: Tuple[Tuple[str, Callable[[Roll], bool], float], ...] = (
    ("algún 5", lambda r: r.has_five, FIVE_RATE),
    ("dobles", lambda r: r.double, DOUBLE_RATE),
    ("para salir", lambda r: r.can_exit, EXIT_RATE),
)
EVENT_KEYS = ("algun5", "dobles", "paraSalir")  # claves de DICE_EVENTS para la API, en el mismo orden
# Tramos de tu P(ganar) justo antes de tirar
BANDS = (
    (0.0, 0.35, "vas perdiendo (<35%)"),
    (0.35, 0.65, "pareja (35-65%)"),
    (0.65, 1.01, "vas ganando (>65%)"),
)
COMEBACK = 0.30   # ganar tras haber bajado de aquí es una remontada
COLLAPSE = 0.70   # perder tras haber pasado de aquí es un derrumbe
LEVEL_GROUPS = ("fuertes", "medios", "flojos")  # tercios de rivales, de menos a más error
ALL_ROLLS = "todas"
# Fichas expuestas: tramos de riesgo previsto y cuándo se avisa
EXPOSURE_BANDS = ((0.0, 0.1), (0.1, 0.25), (0.25, 0.4), (0.4, 1.01))
EXPOSURE_ALERT_Z = 2.0
MORE, LESS = "mas", "menos"  # el rival come más (o menos) de lo que permiten unos dados justos
# Partidas por bote para que el % de victorias tenga un margen de ±10 puntos al 95 %: n = 1,96² · 0,25 / 0,10² ≈ 97
MIN_GAMES_PER_STAKE = 100
# Lo que se compara entre ganadas y perdidas (media por partida)
COMPARISON: Tuple[Tuple[str, Callable[[Game], Optional[float]]], ...] = (
    ("comes", lambda g: g.captures_made),
    ("teComen", lambda g: g.captures_suffered),
    ("tiradas", lambda g: len(g.rolls)),
    ("dadosMios", lambda g: g.dice_mean(True)),
    ("dadosRival", lambda g: g.dice_mean(False)),
    ("suerteNeta", lambda g: g.net_luck if g.measured else None),
    ("ventaja", lambda g: g.edge if g.measured else None),
    ("suerteMasVentaja", lambda g: g.net_luck + g.edge if g.measured else None),
    ("errorMio", lambda g: g.level(True)),
    ("errorRival", lambda g: g.level(False)),
)
BandCell = Tuple[float, float, int]                  # media, margen al 95%, tiradas
GapStats = Tuple[int, Optional[float], Optional[float]]  # tiradas, error medio, sesgo
LuckStats = Tuple[float, float, bool]                # media por partida, margen al 95%, se sale del azar
T = TypeVar("T")


# --- Utilidades ---

def share(part: float, whole: float) -> float:
    return part / whole if whole else 0.0


def clip(p: float) -> float:
    return min(1.0, max(0.0, p))


def sample(items: Sequence[T], limit: int) -> List[T]:
    """Como mucho `limit` elementos repartidos por igual, con el primero y el último (para series largas)."""
    n = len(items)
    if n <= limit:
        return list(items)
    return [items[round(i * (n - 1) / (limit - 1))] for i in range(limit)]


def terciles(items: Sequence[T], key: Callable[[T], float]) -> List[List[T]]:
    """Tres grupos de tamaño parecido, de menor a mayor `key`."""
    ranked = sorted(items, key=key)
    n = len(ranked)
    return [ranked[i * n // 3:(i + 1) * n // 3] for i in range(3)]


def most(games: Sequence[Game], value: Callable[[Roll], Optional[float]], top: int) -> List[Tuple[Game, Roll]]:
    """Las `top` tiradas con mayor |value| (las que no lo tienen no cuentan)."""
    rolls = [(g, r) for g in games for r in g.rolls if value(r) is not None]
    return sorted(rolls, key=lambda item: abs(value(item[1])), reverse=True)[:top]


# --- Resultados ---

def win_record(games: Sequence[Game]) -> Tuple[int, int, float, float]:
    """(ganadas, terminadas, límite bajo, límite alto al 95%)."""
    done = [g for g in games if g.won is not None]
    won = sum(g.won for g in done)
    low, high = wilson(won, len(done))
    return won, len(done), low, high


def cumulative_wins(games: Sequence[Game]) -> List[Tuple[int, float, float, float]]:
    """(nº de partida en orden, % de victorias acumulado, límite bajo, alto) tras cada partida terminada."""
    rows = []
    wins = done = 0
    for number, g in enumerate(games, start=1):
        if g.won is None:
            continue
        done += 1
        wins += g.won
        rate = wins / done
        margin = proportion_margin(rate, done)
        rows.append((number, rate, max(0.0, rate - margin), min(1.0, rate + margin)))
    return rows


def expected_range(games: Sequence[Game]) -> Optional[Tuple[float, float]]:
    """
    P(ganar) esperada solo por el juego: inicio + ventaja. Límite bajo con
    tu "error" tal como lo mide la red; alto sin él (sigues a la búsqueda
    de la web, que mira dos tiradas: casi todo ese "error" es la búsqueda
    corrigiendo a la red).
    """
    measured = [g for g in games if g.measured and g.start is not None]
    if not measured:
        return None
    start = average([g.start for g in measured])
    low = start + average([g.edge for g in measured])
    high = start + average([g.errors(False) for g in measured])
    return clip(low), clip(high)


def swings(games: Sequence[Game]) -> Optional[Tuple[int, int]]:
    """(remontadas, derrumbes) según el medidor; None si ninguna partida terminada tiene medidor."""
    traced = [g for g in games if g.won is not None and g.meter]
    if not traced:
        return None
    comebacks = sum(g.won and min(g.meter) < COMEBACK for g in traced)
    collapses = sum(not g.won and max(g.meter) > COLLAPSE for g in traced)
    return comebacks, collapses


def won_vs_lost(games: Sequence[Game]) -> List[Tuple[str, Optional[float], Optional[float]]]:
    """(clave, media en las ganadas, media en las perdidas); vacío si falta uno de los dos grupos."""
    won = [g for g in games if g.won is True]
    lost = [g for g in games if g.won is False]
    if not won or not lost:
        return []
    rows = []
    for key, value in COMPARISON:
        means = [average([v for v in map(value, group) if v is not None]) for group in (won, lost)]
        rows.append((key, means[0], means[1]))
    return rows


def edge_trace(game: Game) -> List[float]:
    """Ventaja de juego acumulada tras cada tirada de la partida."""
    edge, trace = 0.0, []
    for r in game.rolls:
        if r.error is not None:
            edge += -r.error if r.mine else r.error
        trace.append(edge)
    return trace


# --- Dados ---

def z_score(count: float, n: int, p: float) -> float:
    """Desviaciones típicas respecto a lo esperado con dados justos."""
    return (count - n * p) / math.sqrt(n * p * (1 - p)) if n else 0.0


def alert(z: float, n: int) -> bool:
    """¿Merece ⚠? Solo un z extremo con una muestra grande."""
    return abs(z) > ALERT_Z and n >= MIN_ALERT_ROLLS


def chi_square(faces: Counter) -> float:
    """χ² de las caras frente a un dado justo (0 = reparto perfecto)."""
    total = sum(faces.values())
    if not total:
        return 0.0
    expected = total / 6
    return sum((faces[face] - expected) ** 2 / expected for face in FACES)


def chi_alert(chi: float, n: int) -> bool:
    return chi > CHI2_LIMIT and n >= MIN_ALERT_ROLLS


def sum_probability(total: int) -> float:
    """P(que dos dados justos sumen `total`)."""
    return (6 - abs(total - 7)) / 36


def rolls_of(games: Sequence[Game], mine: bool) -> List[Roll]:
    """Tiradas de un lado, en orden, todas las partidas seguidas."""
    return [r for g in games for r in g.side(mine)]


def dice_rolls(games: Sequence[Game], mine: bool) -> List[Roll]:
    """Las tiradas de un lado que sí son azar: sin las que rotaste con gemas."""
    return [r for r in rolls_of(games, mine) if not r.rotations]


def face_counts(rolls: Sequence[Roll]) -> Counter:
    return Counter(d for r in rolls for d in r.dice)


def sum_counts(rolls: Sequence[Roll]) -> Counter:
    return Counter(sum(r.dice) for r in rolls)


def mean_sum(rolls: Sequence[Roll]) -> Tuple[Optional[float], float]:
    """(media de la suma de los dos dados, su z frente a 7); (None, 0) sin tiradas."""
    n = len(rolls)
    if not n:
        return None, 0.0
    mean = sum(sum(r.dice) for r in rolls) / n
    return mean, (mean - EXPECTED_SUM) / math.sqrt(SUM_VARIANCE / n)


def event_rate(rolls: Sequence[Roll], hit: Callable[[Roll], bool], p: float) -> Tuple[float, float, bool]:
    """(frecuencia observada, z, merece alerta)."""
    hits = sum(hit(r) for r in rolls)
    z = z_score(hits, len(rolls), p)
    return share(hits, len(rolls)), z, alert(z, len(rolls))


def drift(rolls: Sequence[Roll], hit: Callable[[Roll], bool], p: float) -> List[float]:
    """Observadas − esperadas, acumulado tirada a tirada: con dados justos oscila cerca de 0."""
    total, result = 0.0, []
    for r in rolls:
        total += hit(r) - p
        result.append(total)
    return result


def drift_band(k: int, p: float) -> float:
    """±2σ de la deriva tras k tiradas con dados justos."""
    return 2 * math.sqrt(k * p * (1 - p))


# --- Fichas expuestas: ¿te comen lo que predice la IA? ---

class ExposureBand(NamedTuple):
    low: float
    high: float
    count: int
    predicted: float                # riesgo medio que anotó la IA
    real: float                     # fracción que de verdad te comieron
    interval: Tuple[float, float]   # de `real`, al 95% (Wilson: vale con pocos casos y con 0 comidas)


class Exposures(NamedTuple):
    count: int
    expected: float    # fichas que la IA esperaba que te comieran con dados justos
    observed: int      # fichas que te comieron
    z: float
    unforeseen: int    # comidas que la IA daba por imposibles
    bands: List[ExposureBand]

    @property
    def verdict(self) -> Optional[str]:
        """MORE si el rival acierta más que con dados justos, LESS si menos, None si cabe en el azar."""
        if self.z > EXPOSURE_ALERT_Z:
            return MORE
        if self.z < -EXPOSURE_ALERT_Z:
            return LESS
        return None


def exposures(games: Sequence[Game]) -> Optional[Exposures]:
    """
    Riesgo previsto frente a capturas reales. z con la suma de Bernoullis de
    distinta probabilidad: (observadas − esperadas) / √Σ p(1 − p).
    None si ninguna partida guardó el riesgo (las muy antiguas).
    """
    items = [e for g in games for e in g.exposures]
    if not items:
        return None
    expected = sum(p for p, _ in items)
    observed = sum(hit for _, hit in items)
    spread = math.sqrt(sum(p * (1 - p) for p, _ in items))
    bands = []
    for low, high in EXPOSURE_BANDS:
        group = [e for e in items if low <= e[0] < high]
        if group:
            n, hits = len(group), sum(hit for _, hit in group)
            bands.append(ExposureBand(low, min(high, 1.0), n, sum(p for p, _ in group) / n, hits / n, wilson(hits, n)))
    return Exposures(
        count=len(items),
        expected=expected,
        observed=observed,
        z=(observed - expected) / spread if spread else 0.0,
        unforeseen=sum(g.unforeseen for g in games),
        bands=bands,
    )


def exposures_by_stake(games: Sequence[Game]) -> List[Tuple[int, Exposures]]:
    """
    La misma prueba en cada bote (partidas terminadas con bote): si el rival
    rota para comer cuando hay mucho en juego, se ve aquí antes que en el total.
    """
    return [
        (stake, found)
        for stake, group in stake_groups(games)
        if stake is not None
        for found in (exposures(group),)
        if found is not None
    ]


# --- Suerte, nivel, botes y coherencia ---

def luck_per_game(games: Sequence[Game], mine: bool, pure: bool = False) -> LuckStats:
    """
    Suerte media por partida de un lado, su margen al 95% y si se sale del
    azar (con dados justos es 0 de media). Solo partidas medidas. pure=True:
    sin el efecto de cuántos dobles salen y sin tus rotadas (ver datos.py).
    """
    luck = (lambda g: g.pure_luck(mine)) if pure else (lambda g: g.luck(mine))
    mean, margin = mean_margin([luck(g) for g in games if g.measured])
    return mean, margin, abs(mean) > margin > 0


def rival_luck_by_stake(games: Sequence[Game]) -> List[Tuple[int, int, float, float, bool]]:
    """(bote, partidas medidas, suerte pura del rival por partida, margen, se sale del azar) de cada bote."""
    rows = []
    for stake, group in stake_groups(games):
        measured = [g for g in group if g.measured]
        if stake is not None and measured:
            rows.append((stake, len(measured), *luck_per_game(measured, False, pure=True)))
    return rows


def band_luck(games: Sequence[Game]) -> List[Tuple[str, Dict[bool, BandCell]]]:
    """Suerte media por tirada de cada lado según tu P(ganar) antes de tirar."""
    rolls = [r for g in games for r in g.rolls if r.luck is not None]
    rows = []
    for low, high, label in BANDS:
        cells = {}
        for mine, _ in SIDES:
            values = [r.luck for r in rolls if r.mine == mine and low <= r.before < high]
            cells[mine] = (*mean_margin(values), len(values))
        rows.append((label, cells))
    return rows


def by_rival_level(games: Sequence[Game]) -> List[Tuple[str, List[Game]]]:
    """Partidas terminadas en tercios según el error del rival; vacío si no llegan a tres."""
    rated = [g for g in games if g.won is not None and g.level(False) is not None]
    if len(rated) < len(LEVEL_GROUPS):
        return []
    return list(zip(LEVEL_GROUPS, terciles(rated, lambda g: g.level(False))))


def stake_groups(games: Sequence[Game]) -> List[Tuple[Optional[int], List[Game]]]:
    """Partidas terminadas con bote, agrupadas por bote; si hay varios, al final todas juntas (bote None)."""
    staked = [g for g in games if g.stake is not None and g.won is not None]
    stakes = sorted({g.stake for g in staked})
    groups: List[Tuple[Optional[int], List[Game]]] = [(s, [g for g in staked if g.stake == s]) for s in stakes]
    if len(stakes) > 1:
        groups.append((None, staked))
    return groups


def balance(games: Sequence[Game]) -> int:
    """Fichas ganadas − perdidas (en cada partida se gana o se pierde el bote)."""
    return sum(g.stake if g.won else -g.stake for g in games)


def games_missing(count: int) -> int:
    """Partidas que faltan para llegar al mínimo por bote (0 si ya se alcanzó)."""
    return max(0, MIN_GAMES_PER_STAKE - count)


def gap_stats(rolls: Sequence[Roll]) -> GapStats:
    gaps = [r.gap for r in rolls if r.gap is not None]
    return len(gaps), average([abs(v) for v in gaps]), average(gaps)


def coherence(games: Sequence[Game]) -> List[Tuple[str, GapStats]]:
    """Coherencia de la red antes de tirar: todas las tiradas y por fichas en el pasillo."""
    rolls = [r for g in games for r in g.rolls if r.gap is not None]
    rows = [(ALL_ROLLS, gap_stats(rolls))]
    rows += [(label, gap_stats([r for r in rolls if test(r.lane)])) for label, test in LANE_GROUPS]
    return rows