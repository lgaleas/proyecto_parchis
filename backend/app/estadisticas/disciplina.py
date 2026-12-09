# backend/app/estadisticas/disciplina.py
"""
Disciplina de banca: qué bote jugar AHORA, cuándo bajar, cuándo parar,
cuánto esperar y cuál es el mínimo del día. Cinco capas, de más a menos matemática:

1. Banca viva (Kelly). Tus monedas guardadas + lo que ganaste o perdiste en
   las partidas terminadas DESPUÉS de guardarlas (Settings.coins_at). Con
   cada derrota la banca baja y el bote recomendado baja solo.

2. Botes vetados (evidencia por bote). Si en un bote llevas al menos
   MIN_STAKE_GAMES partidas y, mirando SOLO esas (prior uniforme),
   P(ganar menos de la mitad) ≥ BAD_STAKE, ese bote se veta durante VETO
   desde tu última partida en él (los rivales de botes altos rotan más).

3. Tope tras racha. Con LOSS_STREAK derrotas seguidas en la sesión, solo
   se permiten botes MENORES que el último que perdiste. Si sigues
   perdiendo, baja otro escalón. Se levanta al ganar o al empezar otra sesión.

4. Frenos de sesión (los ÚNICOS que te detienen). Reglas fijas sobre la ÚLTIMA sesión:
   - LOSS_STREAK derrotas seguidas → pausa de COOL_DOWN;
   - perder ≥ STOP_LOSS de la banca con la que empezó la sesión → REST sin jugar.
   Una sesión = partidas separadas por menos de SESSION_GAP.

5. Mínimo del día (crecimiento de Kelly). SOLO es una meta: nunca te
   detiene, ni al cumplirlo ni si vas por debajo. El día va de 00:00 a
   23:59 (hora de Ecuador). Solo cuentan las partidas CON BOTE:
   - B = tus monedas al empezar el día = vivas − balance de TODAS las partidas
     con bote de hoy (aunque guardaras las monedas a mitad del día);
   - S = el bote más alto con ventaja que te alcanza con B (y no vetado), p = su p;
   - N = partidas mínimas: la mediana de partidas con bote por día en tus
     últimos DAY_HISTORY días con actividad (DEFAULT_DAY_GAMES sin historial);
   - g = p·ln(1 + S/B) + (1 − p)·ln(1 − S/B): crecimiento geométrico esperado
     por partida;
   - monto mínimo = B · (e^(N·g) − 1). Crece solo con tus monedas.
   El día está cumplido con el monto Y las partidas mínimas. Después puedes
   seguir jugando todo lo que quieras.

Partidas abiertas: no cuentan (no se sabe cómo acabaron). Si una con bote
se quedó a medias después de fijar tus monedas y lleva más de IN_PROGRESS
sin actividad, el consejo es cerrarla primero (abandono con su ganador).
Las horas van en hora de Ecuador sin zona (app/horas.py).
"""

import math
from collections import Counter
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from statistics import median
from typing import FrozenSet, List, Optional, Sequence, Tuple

from . import banca

SESSION_GAP = timedelta(hours=2)    # más separación que esto = sesión nueva
IN_PROGRESS = timedelta(hours=1)    # una abierta con actividad más reciente se está jugando
LOSS_STREAK = 3                     # derrotas seguidas que piden pausa y bajar de bote
COOL_DOWN = timedelta(minutes=30)
STOP_LOSS = 0.10                    # perder el 10% de la banca de inicio de sesión = parar
REST = timedelta(hours=8)
MIN_STAKE_GAMES = 6                 # partidas en un bote antes de poder vetarlo
BAD_STAKE = 0.90                    # P(ganar < ½ en ese bote) a partir de la que se veta
VETO = timedelta(days=7)
DAY_HISTORY = 14                    # días con partidas que definen tu jornada habitual
DEFAULT_DAY_GAMES = 10              # partidas mínimas supuestas mientras no hay días anteriores
PROJECTION_DAYS = 30

PLAY, UP, DOWN, PAUSE, STOP, DONT, PENDING = (
    "jugar", "subir", "bajar", "pausa", "parar_hoy", "no_jugar", "cerrar_pendiente",
)
DAY_PLAYING, DAY_REACHED = "jugando", "cumplida"


def _time(text: Optional[str]) -> Optional[datetime]:
    return datetime.fromisoformat(text) if text else None


def play_day(moment: datetime) -> date:
    """Día de juego de un momento: el día natural (se reinicia a las 00:00)."""
    return moment.date()


def _day_of(game: banca.Result) -> date:
    return play_day(_time(game.ended))


def _stake_balance(games: Sequence[banca.Result]) -> int:
    return sum(g.stake if g.won else -g.stake for g in games if g.stake)


def p_below_half(wins: int, losses: int) -> float:
    """P(p < ½) con prior uniforme: P(Beta(1+G, 1+P) < ½), exacta como cola binomial."""
    a, n = 1 + wins, 1 + wins + losses
    return sum(math.comb(n, j) for j in range(a, n + 1)) / 2 ** n


def finished(games: Sequence[banca.Result]) -> List[banca.Result]:
    """Partidas terminadas (ganadas o perdidas), de la más antigua a la más nueva."""
    return sorted((g for g in games if g.won is not None and g.ended), key=lambda g: g.ended)


# --- 1. Banca viva ---

@dataclass(frozen=True)
class Bankroll:
    saved: int             # las monedas que escribiste
    since: Optional[str]   # cuándo las escribiste
    balance: int           # ± botes de las partidas terminadas después
    games: int

    @property
    def coins(self) -> int:
        return max(0, self.saved + self.balance)


def _after(games: Sequence[banca.Result], since: Optional[datetime]) -> List[banca.Result]:
    """Terminadas con bote después de `since` (las que mueven la banca viva)."""
    return [] if since is None else [g for g in finished(games) if g.stake and _time(g.ended) > since]


def bankroll(games: Sequence[banca.Result], settings: banca.Settings) -> Bankroll:
    after = _after(games, _time(settings.coins_at))
    return Bankroll(settings.coins, settings.coins_at, _stake_balance(after), len(after))


@dataclass(frozen=True)
class Pending:
    id: Optional[str]
    stake: int
    last: datetime   # último registro
    playing: bool    # actividad reciente: se está jugando


def pending(games: Sequence[banca.Result], settings: banca.Settings, now: datetime) -> List[Pending]:
    """Partidas abiertas con bote y registros posteriores a tus monedas: su resultado mueve la banca."""
    since = _time(settings.coins_at)
    if since is None:
        return []
    found = []
    for g in games:
        last = _time(g.ended)
        if g.open and g.stake and last is not None and last > since:
            found.append(Pending(g.id, g.stake, last, now - last < IN_PROGRESS))
    return sorted(found, key=lambda p: p.last)


# --- 2. Botes vetados ---

@dataclass(frozen=True)
class Veto:
    stake: int
    wins: int
    losses: int
    risk: float        # P(ganar menos de la mitad en ese bote)
    until: datetime


def vetoes(games: Sequence[banca.Result], settings: banca.Settings, now: datetime) -> List[Veto]:
    counted = banca.counted(finished(games), settings)
    found = []
    for stake in sorted(set(settings.stakes)):
        at = [g for g in counted if g.stake == stake]
        if len(at) < MIN_STAKE_GAMES:
            continue
        wins = sum(g.won for g in at)
        risk = p_below_half(wins, len(at) - wins)
        until = _time(at[-1].ended) + VETO
        if risk >= BAD_STAKE and now < until:
            found.append(Veto(stake, wins, len(at) - wins, risk, until))
    return found


# --- 3 y 4. Sesión ---

@dataclass(frozen=True)
class Session:
    games: Tuple[banca.Result, ...]
    start_coins: int   # banca al empezar la sesión

    @property
    def wins(self) -> int:
        return sum(g.won for g in self.games)

    @property
    def losses(self) -> int:
        return len(self.games) - self.wins

    @property
    def balance(self) -> int:
        return _stake_balance(self.games)

    @property
    def streak(self) -> int:
        """Derrotas seguidas al final de la sesión."""
        n = 0
        for g in reversed(self.games):
            if g.won:
                break
            n += 1
        return n

    @property
    def drop(self) -> float:
        """Parte de la banca de inicio que se ha perdido (0 si vas ganando)."""
        if self.balance >= 0 or self.start_coins <= 0:
            return 0.0
        return -self.balance / self.start_coins

    @property
    def end(self) -> Optional[datetime]:
        return _time(self.games[-1].ended) if self.games else None

    @property
    def last_stake(self) -> Optional[int]:
        """Bote de tu última partida con bote en la sesión."""
        return next((g.stake for g in reversed(self.games) if g.stake), None)

    @property
    def ceiling(self) -> Optional[int]:
        """Con racha de LOSS_STREAK derrotas: el último bote perdido (solo se permiten botes menores)."""
        if self.streak < LOSS_STREAK:
            return None
        lost = [g.stake for g in self.games[-self.streak:] if g.stake]
        return lost[-1] if lost else None


def last_session(games: Sequence[banca.Result], coins: int) -> Session:
    """Tu última sesión (haya terminado o no). `coins` = banca actual."""
    done = finished(games)
    if not done:
        return Session((), coins)
    run = [done[-1]]
    for g in reversed(done[:-1]):
        nxt = run[0]
        if _time(nxt.started or nxt.ended) - _time(g.ended) > SESSION_GAP:
            break
        run.insert(0, g)
    return Session(tuple(run), coins - _stake_balance(run))


# --- 5. Mínimo del día (solo una meta: nunca detiene) ---

@dataclass(frozen=True)
class DayPlan:
    day: date
    stake: int          # bote del día (el que te alcanza con las monedas de inicio)
    p: float            # tu p estimada en ese bote
    start_coins: int    # monedas al empezar el día (00:00)
    games: int          # partidas mínimas del día
    played: int         # partidas con bote terminadas hoy
    unstaked: int       # partidas sin bote terminadas hoy (no cuentan)
    balance: int        # ± monedas de hoy
    goal: int           # monto mínimo del día
    growth: float       # monto mínimo / monedas de inicio
    positive: float     # P(cerrar el día en positivo jugando `games` partidas)
    projection: int     # monedas en PROJECTION_DAYS días al mismo ritmo
    days: int           # días con partidas en los que se basa `games` (0 = sin historial)

    @property
    def coins_done(self) -> bool:
        return self.balance >= self.goal

    @property
    def games_done(self) -> bool:
        return self.played >= self.games

    @property
    def coins_left(self) -> int:
        """Monedas que faltan para el monto mínimo (0 si ya está)."""
        return max(0, self.goal - self.balance)

    @property
    def wins_left(self) -> int:
        """Victorias netas (ganadas − perdidas) al bote del día que faltan para el monto mínimo."""
        return math.ceil(self.coins_left / self.stake)

    @property
    def games_left(self) -> int:
        return max(0, self.games - self.played)

    @property
    def extra(self) -> int:
        """Lo que llevas por encima del monto mínimo (0 si no llegas)."""
        return max(0, self.balance - self.goal)

    @property
    def status(self) -> str:
        return DAY_REACHED if self.coins_done and self.games_done else DAY_PLAYING


def usual_games(done: Sequence[banca.Result], today: date) -> Tuple[int, int]:
    """(mediana de partidas con bote por día en tus últimos DAY_HISTORY días con actividad, días usados)."""
    per_day = Counter(_day_of(g) for g in done if g.stake and _day_of(g) < today)
    recent = [per_day[d] for d in sorted(per_day)[-DAY_HISTORY:]]
    if not recent:
        return DEFAULT_DAY_GAMES, 0
    return max(1, round(median(recent))), len(recent)


def log_growth(p: float, stake: int, coins: int) -> float:
    """Crecimiento geométrico esperado por partida apostando `stake` de `coins` (−inf si te arruina)."""
    if stake >= coins:
        return -math.inf
    x = stake / coins
    return p * math.log1p(x) + (1 - p) * math.log1p(-x)


def p_positive(p: float, n: int) -> float:
    """P(ganar más de la mitad de `n` partidas al mismo bote): cerrar el día en positivo."""
    return sum(math.comb(n, k) * p ** k * (1 - p) ** (n - k) for k in range(n // 2 + 1, n + 1))


def day_plan(games: Sequence[banca.Result], plan: banca.Plan, money: Bankroll, now: datetime) -> Optional[DayPlan]:
    """
    El mínimo de hoy; None si con tus monedas de inicio no hay un bote con ventaja que te alcance.
    Cuentan TODAS las partidas con bote de hoy, también las terminadas antes de guardar tus monedas:
    las monedas de inicio se reconstruyen restando su balance a tus monedas actuales.
    """
    today = play_day(now)
    done = finished(games)
    todays = [g for g in done if _day_of(g) == today]
    played = [g for g in todays if g.stake]
    balance = _stake_balance(played)
    start = money.coins - balance
    if start <= 0:
        return None
    row = max(
        (r for r in plan.rows if r.playable and r.stake not in plan.banned and r.required <= start and r.stake < start),
        key=lambda r: r.stake,
        default=None,
    )
    if row is None:
        return None
    p = row.posterior.mean
    g = log_growth(p, row.stake, start)
    if g <= 0:
        return None
    n, days = usual_games(done, today)
    growth = math.expm1(n * g)
    return DayPlan(
        day=today,
        stake=row.stake,
        p=p,
        start_coins=start,
        games=n,
        played=len(played),
        unstaked=len(todays) - len(played),
        balance=balance,
        goal=max(1, round(start * growth)),
        growth=growth,
        positive=p_positive(p, n),
        projection=round(start * math.exp(PROJECTION_DAYS * n * g)),
        days=days,
    )


# --- El consejo ---

@dataclass(frozen=True)
class Advice:
    state: str                    # PLAY · UP · DOWN · PAUSE · STOP · DONT · PENDING
    stake: Optional[int]          # bote que toca (también durante la pausa: el de cuando termine)
    previous: Optional[int]       # bote de tu última partida en la sesión
    ceiling: Optional[int]        # tras una racha, solo botes menores que este
    wait_until: Optional[datetime]
    reasons: Tuple[dict, ...]
    plan: banca.Plan              # el plan con la banca viva, vetos y tope
    bankroll: Bankroll
    session: Session              # la sesión en curso (vacía si ya terminó)
    vetoes: Tuple[Veto, ...]
    pending: Tuple[Pending, ...]
    day: Optional[DayPlan]        # mínimo de hoy (None sin ventaja)


def _banned(settings: banca.Settings, found: Sequence[Veto], ceiling: Optional[int]) -> FrozenSet[int]:
    banned = {v.stake for v in found}
    if ceiling is not None:
        banned |= {s for s in settings.stakes if s >= ceiling}
    return frozenset(banned)


def advise(games: Sequence[banca.Result], settings: banca.Settings, now: datetime, seed: int = 0) -> Advice:
    money = bankroll(games, settings)
    last = last_session(games, money.coins)
    alive = last.end is not None and now - last.end <= SESSION_GAP
    current = last if alive else Session((), money.coins)
    ceiling = current.ceiling
    found = tuple(vetoes(games, settings, now))
    banned = _banned(settings, found, ceiling)
    plan = banca.plan(games, replace(settings, coins=money.coins), seed, banned)
    waiting = tuple(pending(games, settings, now))
    day = day_plan(games, plan, money, now)

    best = plan.recommended or plan.trial
    stake = best.stake if best else None
    previous = current.last_stake
    reasons: List[dict] = [
        {"tipo": "veto", "bote": v.stake, "ganadas": v.wins, "perdidas": v.losses,
         "probPerder": v.risk, "hasta": v.until.isoformat(timespec="minutes")}
        for v in found
    ]
    if ceiling is not None:
        reasons.append({"tipo": "tope", "bote": ceiling, "derrotas": current.streak})

    stale = [p for p in waiting if not p.playing]
    wait = None
    if stale:
        state = PENDING
        reasons = [{"tipo": "pendiente", "partida": p.id, "bote": p.stake,
                    "ultima": p.last.isoformat(timespec="minutes")} for p in stale] + reasons
    elif last.drop >= STOP_LOSS and last.end + REST > now:
        wait, state = last.end + REST, STOP
        reasons.insert(0, {"tipo": "perdida_sesion", "perdido": -last.balance,
                           "limite": math.ceil(STOP_LOSS * last.start_coins),
                           "monedasInicio": last.start_coins})
    elif last.streak >= LOSS_STREAK and last.end + COOL_DOWN > now:
        wait, state = last.end + COOL_DOWN, PAUSE
        reasons.insert(0, {"tipo": "racha", "derrotas": last.streak,
                           "probabilidad": (1 - plan.total.mean) ** last.streak})
    elif stake is None:
        state = DONT
    elif previous and stake < previous:
        state = DOWN
    elif previous and stake > previous:
        state = UP
    else:
        state = PLAY

    # Bajada por banca (Kelly), no por veto ni por tope: también se dice durante una pausa
    if previous and stake is not None and stake < previous and previous not in banned:
        row = next((r for r in plan.rows if r.stake == previous), None)
        reasons.append({"tipo": "banca", "bote": previous, "monedas": money.coins,
                        "necesita": None if row is None or row.required is None else math.ceil(row.required)})

    return Advice(state, stake, previous, ceiling, wait, tuple(reasons), plan, money, current, found, waiting, day)