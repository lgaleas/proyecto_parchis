# backend/app/estadisticas/banca.py
"""
Gestión de banca: qué bote jugar con las monedas que tienes.

No hay nada que configurar salvo tus monedas, los botes de la app y si
juegas con gemas: todo lo demás sale de tus partidas y se reajusta con cada una.

1. p = tu probabilidad de ganar una partida, SOLO de tus partidas
   terminadas (ganadas o perdidas). Si alguien abandona, la partida se
   cierra con su resultado (POST /partidas/{id}/abandonar); una partida que
   sigue abierta no cuenta: no se sabe cómo acabó.
   Si juegas SIN gemas (Settings.gems = False) solo cuentan las partidas en
   las que no rotaste. Es prudente pero no perfecto: las partidas sin rotar
   tienden a ser las que no necesitaron gemas, así que tu p real puede ser algo menor.
2. p parte de un registro imaginario de PRIOR_GAMES partidas al 50%: con
   pocas partidas casi no se mueve y con más se acerca sola a tu % real.
3. Kelly (apuesta 1:1, sin comisión): f* = 2p − 1. Se arriesga KELLY_SHARE (¼).
4. Banca necesaria = bote ÷ (KELLY_SHARE · f*). Recomendado: el bote más
   alto cuya banca necesaria ya tienes y que no esté vetado.
5. Sin ninguna partida terminada p = 50%: bote de PRUEBA (el más alto que
   no pase de TRIAL_SHARE de tus monedas). Con partidas y sin ventaja, nada.

    global:  Beta(PRIOR/2 + ganadas, PRIOR/2 + perdidas)
    un bote: hereda la media del RESTO de tus partidas con el peso de
             STAKE_WEIGHT partidas imaginarias y suma encima las suyas.

Los botes vetados (`banned`) los decide disciplina.py; aquí solo se
apartan de la recomendación y se marcan como "vetado".

La simulación muestrea p de la posterior entera (una p por camino) y juega
el MISMO bote SIM_GAMES veces desde tus monedas: ruina = en algún momento no
te alcanza para otra partida de ese bote.

Los ajustes viven en ajustes/banca.json (fuera de partidas/ y de models/).
"""

import os
from dataclasses import dataclass
from typing import FrozenSet, List, NamedTuple, Optional, Sequence, Tuple

import numpy as np

from .. import archivo
from .metricas import win_record

SETTINGS_PATH = os.environ.get("PARCHIS_BANCA", "ajustes/banca.json")
DEFAULT_STAKES = (500, 2_000, 10_000, 50_000, 250_000, 1_000_000, 5_000_000, 10_000_000, 20_000_000, 30_000_000)
KELLY_SHARE = 0.25   # se arriesga ¼ de lo que dice Kelly
PRIOR_GAMES = 40     # prior: 20 ganadas y 20 perdidas imaginarias
STAKE_WEIGHT = 10    # partidas imaginarias que hereda cada bote del resto de tu registro
TRIAL_SHARE = 0.01   # sin partidas: el bote de prueba no pasa del 1% de tus monedas
SIM_GAMES = 100      # partidas seguidas que juega cada camino simulado
SIM_PATHS = 10_000   # caminos simulados por bote
WORST = 0.10         # "peor 10%": percentil de la banca final
LOAD_ERRORS = (OSError, ValueError, TypeError, AttributeError, KeyError)

# Estado de cada bote
RECOMMENDED = "recomendado"   # el que toca jugar ahora
TRIAL = "prueba"              # sin partidas terminadas: bote pequeño para empezar
AFFORDABLE = "asequible"      # te alcanza, pero hay uno más alto que también
SHORT = "faltan"              # tiene ventaja, pero aún no te alcanza
NO_EDGE = "sin_ventaja"       # con tu p no compensa jugarlo
BLOCKED = "vetado"            # prohibido por ahora (mala evidencia o racha: ver disciplina.py)
# Veredicto global (además de TRIAL, NO_EDGE y BLOCKED)
PLAY = "jugar"
SAVE_UP = "faltan_monedas"


class Result(NamedTuple):
    """Lo único que la banca necesita de una partida guardada."""
    stake: Optional[int]
    won: Optional[bool]            # None = sigue abierta: no cuenta
    rotated: bool = False          # gastaste alguna gema en esa partida
    started: Optional[str] = None  # hora de inicio (Ecuador, sin zona)
    ended: Optional[str] = None    # hora del último registro (None sin registros)
    open: bool = False             # sin ganador todavía
    id: Optional[str] = None


# --- Ajustes (los escribes tú) ---

@dataclass(frozen=True)
class Settings:
    coins: int = 0
    stakes: Tuple[int, ...] = DEFAULT_STAKES
    gems: bool = True               # False = solo cuentan las partidas sin rotar
    coins_at: Optional[str] = None  # cuándo escribiste las monedas (desde ahí se suma el balance)

    def __post_init__(self) -> None:
        if self.coins < 0 or not self.stakes or any(s <= 0 for s in self.stakes):
            raise ValueError("Monedas y botes deben ser positivos")

    def to_json(self) -> dict:
        return {"monedas": self.coins, "botes": list(self.stakes), "gemas": self.gems, "monedasFecha": self.coins_at}

    @classmethod
    def from_json(cls, data: dict) -> "Settings":
        """Desde el archivo o el cuerpo de la petición. Botes sin repetir y ordenados; claves de más se ignoran."""
        default = cls()
        return cls(
            coins=int(data.get("monedas", default.coins)),
            stakes=tuple(sorted({int(s) for s in data.get("botes", default.stakes)})),
            gems=bool(data.get("gemas", default.gems)),
            coins_at=data.get("monedasFecha"),
        )


def load(path: Optional[str] = None) -> Settings:
    """Los ajustes guardados; los de por defecto si aún no hay o el archivo está roto."""
    try:
        return Settings.from_json(archivo.load(path or SETTINGS_PATH))
    except LOAD_ERRORS:
        return Settings()


def save(settings: Settings, path: Optional[str] = None) -> str:
    path = path or SETTINGS_PATH
    archivo.write(path, settings.to_json())
    return path


def counted(games: Sequence[Result], settings: Settings) -> List[Result]:
    """Las partidas que miden tu p: sin gemas, solo las que no rotaste."""
    return list(games) if settings.gems else [g for g in games if not g.rotated]


# --- p de tus partidas ---

@dataclass(frozen=True)
class Posterior:
    alpha: float
    beta: float

    @property
    def mean(self) -> float:
        return self.alpha / (self.alpha + self.beta)


def _record(games: Sequence[Result]) -> Tuple[int, int]:
    """(ganadas, perdidas) de las partidas terminadas."""
    won, done, _, _ = win_record(games)
    return won, done - won


def _at(games: Sequence[Result], stake: int) -> List[Result]:
    return [g for g in games if g.stake == stake]


def total_posterior(games: Sequence[Result]) -> Posterior:
    wins, losses = _record(games)
    half = PRIOR_GAMES / 2
    return Posterior(half + wins, half + losses)


def stake_posterior(games: Sequence[Result], stake: int) -> Posterior:
    """p de un bote: la media del resto de tus partidas como prior (shrinkage) y sus partidas encima."""
    wins, losses = _record(_at(games, stake))
    total = total_posterior(games)
    rest = Posterior(total.alpha - wins, total.beta - losses)
    weight = min(STAKE_WEIGHT, rest.alpha + rest.beta)
    return Posterior(weight * rest.mean + wins, weight * (1 - rest.mean) + losses)


# --- Kelly ---

def kelly_fraction(p: float) -> float:
    """Kelly completo de una apuesta 1:1 (negativo = no hay ventaja)."""
    return 2 * p - 1


def required_bankroll(stake: int, p: float) -> Optional[float]:
    """Monedas para jugar ese bote; None si con esa p no hay ventaja."""
    fraction = KELLY_SHARE * kelly_fraction(p)
    return stake / fraction if fraction > 0 else None


# --- Simulación ---

@dataclass(frozen=True)
class Simulation:
    ruin: float    # P(que en algún momento no te alcance para otra partida de ese bote)
    median: float  # banca final mediana
    worst: float   # banca final del peor 10%


def simulate(
    coins: int, stake: int, posterior: Posterior,
    seed: int = 0, games: int = SIM_GAMES, paths: int = SIM_PATHS,
) -> Simulation:
    """Juega `games` partidas seguidas a ese bote, con una p de la posterior por camino."""
    if coins < stake:
        return Simulation(1.0, float(coins), float(coins))
    rng = np.random.default_rng(seed)
    p = rng.beta(posterior.alpha, posterior.beta, size=paths)
    won = rng.random((paths, games)) < p[:, None]
    balance = coins + np.cumsum(np.where(won, float(stake), -float(stake)), axis=1)
    broke = balance < stake
    ruined = broke.any(axis=1)
    final = np.where(ruined, balance[np.arange(paths), broke.argmax(axis=1)], balance[:, -1])
    return Simulation(float(ruined.mean()), float(np.median(final)), float(np.quantile(final, WORST)))


# --- Plan ---

@dataclass(frozen=True)
class StakeRow:
    stake: int
    wins: int
    losses: int
    posterior: Posterior       # su media es la p con la que se apuesta
    fraction: float            # parte de la banca que se arriesga (0 sin ventaja)
    required: Optional[float]  # banca necesaria; None sin ventaja
    simulation: Simulation

    @property
    def playable(self) -> bool:
        return self.required is not None


@dataclass(frozen=True)
class Plan:
    coins: int
    wins: int
    losses: int
    interval: Optional[Tuple[float, float]]  # de tu % de victorias al 95% (None sin partidas)
    total: Posterior
    rows: Tuple[StakeRow, ...]             # de menor a mayor bote
    recommended: Optional[StakeRow]        # el bote más alto permitido que te puedes permitir
    trial: Optional[StakeRow]              # sin partidas: bote pequeño para empezar a medir
    up: Optional[StakeRow]                 # el próximo que alcanzarás
    fallback: Optional[StakeRow]           # al que bajar si caes de la banca del recomendado
    banned: FrozenSet[int] = frozenset()   # botes vetados ahora mismo

    def status(self, row: StakeRow) -> str:
        if row.stake in self.banned:
            return BLOCKED
        if self.trial is not None and row.stake == self.trial.stake:
            return TRIAL
        if not row.playable:
            return NO_EDGE
        if self.recommended is not None and row.stake == self.recommended.stake:
            return RECOMMENDED
        return AFFORDABLE if row.required <= self.coins else SHORT

    @property
    def verdict(self) -> str:
        if self.recommended is not None:
            return PLAY
        if self.trial is not None:
            return TRIAL
        if any(r.playable and r.stake not in self.banned for r in self.rows):
            return SAVE_UP
        if any(r.playable for r in self.rows):
            return BLOCKED
        return NO_EDGE


def stake_row(games: Sequence[Result], settings: Settings, stake: int, seed: int = 0) -> StakeRow:
    wins, losses = _record(_at(games, stake))
    posterior = stake_posterior(games, stake)
    p = posterior.mean
    return StakeRow(
        stake=stake,
        wins=wins,
        losses=losses,
        posterior=posterior,
        fraction=max(0.0, KELLY_SHARE * kelly_fraction(p)),
        required=required_bankroll(stake, p),
        simulation=simulate(settings.coins, stake, posterior, seed),
    )


def plan(
    games: Sequence[Result], settings: Settings, seed: int = 0, banned: FrozenSet[int] = frozenset(),
) -> Plan:
    games = counted(games, settings)
    won, done, low, high = win_record(games)
    rows = tuple(stake_row(games, settings, s, seed) for s in sorted(set(settings.stakes)))
    allowed = [r for r in rows if r.stake not in banned]
    playable = [r for r in allowed if r.playable]

    recommended = max((r for r in playable if r.required <= settings.coins), key=lambda r: r.stake, default=None)
    trial = None
    if done == 0:
        trial = max((r for r in allowed if r.stake <= settings.coins * TRIAL_SHARE), key=lambda r: r.stake, default=None)
    # La banca necesaria no crece con el bote (cada bote tiene su propia p): el próximo
    # que alcanzarás es, entre los más altos, el que MENOS banca pide (a igualdad, el mayor).
    higher = [r for r in playable if recommended is None or r.stake > recommended.stake]
    up = min(higher, key=lambda r: (r.required, -r.stake), default=None)
    fallback = None
    if recommended is not None:
        fallback = max(
            (r for r in playable if r.stake < recommended.stake and r.required < recommended.required),
            key=lambda r: r.stake,
            default=None,
        )
    return Plan(
        coins=settings.coins,
        wins=won,
        losses=done - won,
        interval=(low, high) if done else None,
        total=total_posterior(games),
        rows=rows,
        recommended=recommended,
        trial=trial,
        up=up,
        fallback=fallback,
        banned=frozenset(banned),
    )