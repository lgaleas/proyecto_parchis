# backend/app/estadisticas/datos.py
"""
Lo que se mide de cada partida guardada, tirada a tirada. La API solo suma y promedia estos registros (ver metricas.py).

Sin modelo se cuentan dados, capturas, duración, rotadas, el medidor tal
como lo mostró la web y las fichas expuestas (el riesgo que anotó la IA
antes de cada turno del rival y si de verdad te comieron). Con modelo,
cada tirada lleva además su suerte, el error de quien la jugó, lo que
había en juego y la coherencia de la red, medidos SIEMPRE con la misma
vara (la red, sin buscar), como hacen los analizadores de backgammon:
- suerte = lo que vale jugar esa tirada lo mejor posible − la media de las
  36 tiradas posibles (0 de media por construcción);
- suerte pura = lo mismo frente a la media de su CATEGORÍA (dobles o no
  dobles), sin las tiradas que rotaste. Con dados justos dentro de cada
  categoría es 0 de media AUNQUE la app saque más dobles de la cuenta: si
  la suerte de un lado es positiva pero su suerte pura no, la causa es la
  frecuencia de dobles; si la pura también lo es, ese lado elige qué
  tiradas se queda (huella de rotar con gemas);
- error = lo que vale jugarla lo mejor posible − lo que valía cómo se jugó (≥ 0);
- en juego (stakes) = la mejor forma de jugarla − la peor;
- coherencia = media tras las 36 tiradas − lo que dice la red antes de tirar.
Suerte, error y lo que había en juego van siempre desde QUIEN TIRA.

Tu "error" se mide con la red sin buscar, pero en la web juegas con la
búsqueda a dos tiradas: si sigues a la IA, ese error es casi todo la
búsqueda corrigiendo a la red (por eso metricas.expected_range da un rango).

Nivel de juego: solo cuentan las decisiones REALES, las tiradas en las que
iba al menos CHOICE_STAKES entre la mejor y la peor forma de jugarlas. Con
menos de MIN_DECISIONS decisiones reales no se juzga (Game.level es None).

Con eso, a lo largo de una partida el medidor se mueve casi exactamente:
    final − inicio = suerte neta + ventaja de juego (+ incoherencias de la red)
donde ventaja de juego = errores del rival − tus errores (Game.edge).

Un ajuste manual del tablero o un abandono corta la tirada en curso: su
error no se mide, porque no se sabe cómo se jugó de verdad.

Tus rivales son personas distintas en cada partida: su nivel se mide por
partida (Game.level), nunca como si fueran un único jugador.

Rotadas: los dados a los que llegaste rotando con gemas no son azar.
Cada tirada guarda cuántas gemas costó (Roll.rotations) y las estadísticas
de dados las dejan fuera; tu "suerte" sí las incluye (la pura no).

Fichas expuestas: el diario guarda en `fichasEnPeligro` (journal.annotate)
la probabilidad de que el rival coma cada ficha tuya justo antes de su
turno. Se compara con lo que pasó en ese turno entero (con sus tiradas
extra por dobles).
"""

import os
from dataclasses import dataclass, replace
from datetime import datetime
from typing import Dict, List, Optional, Sequence, Tuple

from .. import archivo
from ..ai.agent import Agent, Dice, roll_average
from ..ai.features import DICE_OUTCOMES, META_SLOT, OWN_PATH_CELLS, own_slot
from ..engine.constants import PLAYER_PREFIX, PLAYERS
from ..engine.engine import FIVE, TurnState
from ..engine.state import GameState
from ..replay import CUTS, walk

CAPTURE_EVENTS = ("CAPTURA", "CAPTURA_SALIDA")
CHOICE_STAKES = 0.01  # una tirada es una decisión real si entre su mejor y su peor jugada va ≥ 1 punto
MIN_DECISIONS = 8     # con menos decisiones reales no se juzga el nivel de un jugador

Exposure = Tuple[float, bool]  # (riesgo previsto, te la comieron en ese turno del rival)


def average(values: Sequence[float]) -> Optional[float]:
    return sum(values) / len(values) if values else None


@dataclass(frozen=True)
class Roll:
    hora: str
    mine: bool       # la tiraste tú
    dice: Dice
    at_home: bool    # quien tira tenía fichas en casa
    decided: bool    # el motor preguntó cómo jugarla (aunque todo acabara igual)
    lane: int        # fichas en el pasillo antes de tirar (de los dos, sin contar la meta)
    rotations: int = 0              # gemas gastadas rotando hasta estos dados (solo las tuyas)
    before: Optional[float] = None  # tu P(ganar) antes de tirar: media de las 36 tiradas
    luck: Optional[float] = None    # para quien tira
    luck_pure: Optional[float] = None  # frente a la media de su categoría; None si se rotó
    error: Optional[float] = None   # de quien tira (≥ 0); None si la tirada quedó a medias
    gap: Optional[float] = None     # coherencia de la red (para ti)
    stakes: Optional[float] = None  # mejor − peor forma de jugarla, para quien tira

    @property
    def double(self) -> bool:
        return self.dice[0] == self.dice[1]

    @property
    def has_five(self) -> bool:
        return FIVE in self.dice

    @property
    def can_exit(self) -> bool:
        return self.has_five or sum(self.dice) == FIVE

    @property
    def choice(self) -> bool:
        """Decisión real y medida: había algo en juego y se sabe cómo se jugó."""
        return self.error is not None and self.stakes is not None and self.stakes >= CHOICE_STAKES


@dataclass(frozen=True)
class Game:
    source: str                  # nombre del archivo
    id: str                      # UUID de la partida (el mismo que usa /partidas/{id})
    status: str                  # archivo.WON / LOST / OPEN
    started: str
    stake: Optional[int]
    minutes: float
    rolls: Tuple[Roll, ...]
    meter: Tuple[float, ...]     # tu P(ganar) tras cada paso, tal como la mostró la web
    captures_made: int
    captures_suffered: int
    exposures: Tuple[Exposure, ...]  # cada ficha tuya expuesta al empezar un turno del rival
    unforeseen: int              # fichas tuyas comidas que la IA daba por imposibles
    followed: int                # jugadas tuyas que siguieron a la IA
    my_moves: int
    measured: bool

    @property
    def won(self) -> Optional[bool]:
        return None if self.status == archivo.OPEN else self.status == archivo.WON

    def side(self, mine: bool) -> List[Roll]:
        return [r for r in self.rolls if r.mine == mine]

    def luck(self, mine: bool) -> float:
        return sum(r.luck for r in self.side(mine) if r.luck is not None)

    def pure_luck(self, mine: bool) -> float:
        """Suerte sin el efecto de cuántos dobles salen y sin tus tiradas rotadas."""
        return sum(r.luck_pure for r in self.side(mine) if r.luck_pure is not None)

    @property
    def net_luck(self) -> float:
        return self.luck(True) - self.luck(False)

    def errors(self, mine: bool) -> float:
        """Puntos que regaló ese lado en la partida por jugar peor que la red."""
        return sum(r.error for r in self.side(mine) if r.error is not None)

    @property
    def edge(self) -> float:
        """Ventaja de juego: lo que regaló el rival menos lo que regalaste tú."""
        return self.errors(False) - self.errors(True)

    @property
    def start(self) -> Optional[float]:
        """Tu P(ganar) antes de la primera tirada medida."""
        return next((r.before for r in self.rolls if r.before is not None), None)

    @property
    def rotations(self) -> int:
        return sum(r.rotations for r in self.rolls)

    def decisions(self, mine: bool) -> List[Roll]:
        """Decisiones reales de ese lado (ver Roll.choice)."""
        return [r for r in self.side(mine) if r.choice]

    def level(self, mine: bool) -> Optional[float]:
        """
        Error medio por decisión real: cuánto jugó peor que la red. None sin
        modelo o con menos de MIN_DECISIONS decisiones reales (no se puede juzgar).
        """
        chosen = self.decisions(mine)
        if len(chosen) < MIN_DECISIONS:
            return None
        return average([r.error for r in chosen])

    def dice_mean(self, mine: bool) -> Optional[float]:
        return average([sum(r.dice) for r in self.side(mine)])


def roll_values(agent: Agent, game: GameState, perspective: str) -> Tuple[Dict[Dice, float], float]:
    """
    P(ganar) de `perspective` tras cada una de las 21 tiradas distintas si
    quien tira la juega entera lo mejor posible según la red, y su media
    ponderada sobre las 36.
    """
    best = agent.dice_values(game, perspective)
    return best, roll_average(best)


def category_mean(values: Dict[Dice, float], double: bool) -> float:
    """Media de las tiradas de una categoría (dobles o no dobles) con sus pesos sobre las 36."""
    chosen = [(d1, d2, w) for d1, d2, w in DICE_OUTCOMES if (d1 == d2) == double]
    return sum(w * values[(d1, d2)] for d1, d2, w in chosen) / sum(w for _, _, w in chosen)


def stakes_of(agent: Agent, turn: TurnState) -> float:
    """Lo que va de la mejor a la peor forma de terminar la tirada, para quien decide (0 si acaban igual)."""
    values = [value for _, _, value in agent.roll_options(turn)]
    return max(values) - min(values)


def lane_pieces(game: GameState) -> int:
    """Fichas de ambos jugadores en su pasillo, sin contar las que ya están en la meta."""
    return sum(
        OWN_PATH_CELLS < own_slot(p.position, player) < META_SLOT
        for player in PLAYERS
        for p in game.player_pieces(player)
    )


def _at_home(game: GameState, player: str) -> bool:
    return any(p.position == "home" for p in game.player_pieces(player))


def _rolls(data: dict, agent: Optional[Agent]) -> List[Roll]:
    me = data["yo"]
    rolls: List[Roll] = []
    playing = None  # (índice de la tirada en curso, signo, valor de jugarla lo mejor posible)
    for step in walk(data):
        entry = step.entry
        if entry["tipo"] in CUTS:
            playing = None  # la tirada en curso quedó cortada: su error no se puede medir
            continue
        if entry["tipo"] == "tirada":
            game = step.before.game
            roll = Roll(
                hora=entry["hora"],
                mine=entry["esMio"],
                dice=tuple(entry["dados"]),
                at_home=_at_home(game, entry["jugador"]),
                decided=step.after.pending is not None,
                lane=lane_pieces(game),
                rotations=entry.get("rotadas", 0),
            )
            if agent is not None:
                best, expected = roll_values(agent, game, me)
                direct = agent.win_probabilities([step.before], me)[0]
                sign = 1 if roll.mine else -1
                value = best[tuple(sorted(roll.dice))]
                pure = None if roll.rotations else sign * (value - category_mean(best, roll.double))
                roll = replace(
                    roll,
                    before=expected,
                    luck=sign * (value - expected),
                    luck_pure=pure,
                    gap=expected - direct,
                    stakes=stakes_of(agent, step.after) if roll.decided else 0.0,
                )
                playing = (len(rolls), sign, value)
            rolls.append(roll)
        if playing is not None and step.after.pending is None:
            index, sign, value = playing
            reached = agent.win_probabilities([step.after], me)[0]
            rolls[index] = replace(rolls[index], error=sign * (value - reached))
            playing = None
    return rolls


# --- Capturas y fichas expuestas (sin la red: solo el diario) ---

def _captured(entries: Sequence[dict]) -> List[str]:
    """Fichas comidas en esas entradas, en orden."""
    return [
        event.split(":")[1]
        for entry in entries
        for event in entry["eventos"]
        if event.split(":")[0] in CAPTURE_EVENTS
    ]


def _captures(data: dict) -> Tuple[int, int]:
    """(fichas rivales que comiste, fichas tuyas que te comieron)."""
    mine = PLAYER_PREFIX[data["yo"]]
    captured = _captured(data["jugadas"])
    suffered = sum(piece.startswith(mine) for piece in captured)
    return len(captured) - suffered, suffered


def _rival_turn(entries: Sequence[dict], start: int) -> List[dict]:
    """Entradas del turno del rival que empieza en `start`, con sus tiradas extra por dobles."""
    turn = []
    for entry in entries[start:]:
        if entry["esMio"] or entry["tipo"] in CUTS:
            break
        turn.append(entry)
    return turn


def _exposures(data: dict) -> Tuple[Tuple[Exposure, ...], int]:
    """
    (riesgo previsto, te la comieron) de cada ficha tuya expuesta al empezar
    un turno del rival, y cuántas te comieron sin que la IA lo previera.
    Solo cuentan los turnos que empiezan tras una entrada tuya o un ajuste:
    las tiradas extra por dobles ya están dentro del riesgo previsto.
    """
    entries = data["jugadas"]
    mine = PLAYER_PREFIX[data["yo"]]
    found: List[Exposure] = []
    unforeseen = 0
    for i in range(1, len(entries)):
        entry, before = entries[i], entries[i - 1]
        if entry["tipo"] != "tirada" or entry["esMio"]:
            continue
        starts_turn = before["esMio"] or before["tipo"] in CUTS
        if not starts_turn or "fichasEnPeligro" not in before:
            continue
        risk = before["fichasEnPeligro"]
        captured = {p for p in _captured(_rival_turn(entries, i)) if p.startswith(mine)}
        found += [(p, piece_id in captured) for piece_id, p in risk.items()]
        unforeseen += len(captured - set(risk))
    return tuple(found), unforeseen


def _minutes(entries: List[dict]) -> float:
    if len(entries) < 2:
        return 0.0
    start, end = (datetime.fromisoformat(e["hora"]) for e in (entries[0], entries[-1]))
    return (end - start).total_seconds() / 60


def game_record(data: dict, agent: Optional[Agent] = None, source: str = "") -> Game:
    """Registro de una partida. ValueError si no se puede rejugar con el motor actual."""
    entries = data["jugadas"]
    made, suffered = _captures(data)
    exposures, unforeseen = _exposures(data)
    summary = data.get("resumen", {})
    return Game(
        source=source,
        id=data.get("id", ""),
        status=archivo.status_of(data),
        started=data["inicio"],
        stake=data.get("bote"),
        minutes=_minutes(entries),
        rolls=tuple(_rolls(data, agent)),
        meter=tuple(e["probabilidadGanar"] for e in entries if e.get("probabilidadGanar") is not None),
        captures_made=made,
        captures_suffered=suffered,
        exposures=exposures,
        unforeseen=unforeseen,
        followed=summary.get("siguiendoIA", 0),
        my_moves=summary.get("jugadasMias", 0),
        measured=agent is not None,
    )


def load_game(path: str, agent: Optional[Agent] = None) -> Game:
    return game_record(archivo.load(path), agent, os.path.basename(path))