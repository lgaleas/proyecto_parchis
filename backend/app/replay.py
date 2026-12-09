# backend/app/replay.py
"""
Vuelve a jugar con el motor una partida guardada (partidas/<resultado>/*.json),
paso a paso, comprobando que cada entrada da los mismos eventos que se
guardaron. Los ajustes manuales del tablero y los abandonos se aplican tal cual.


- walk / rolls: los usan el analizador, la calibración y las estadísticas.
- restore: reconstruye la partida entera (con su historial para deshacer)
  cuando la API se reinicia con partidas abiertas.
"""

from dataclasses import dataclass
from typing import Iterator, List, Optional, Tuple

from .engine.engine import TurnState
from .session import GameSession, Option

# Registros que cortan la tirada en curso: no se sabe cómo se habría jugado de verdad
CUTS = ("ajuste", "abandono")


@dataclass(frozen=True)
class Step:
    number: int                  # posición de la entrada en el diario (1..n)
    entry: dict
    before: TurnState
    after: TurnState
    options: Tuple[Option, ...]  # vacío en tiradas, ajustes y abandonos
    chosen: Optional[int]        # índice en `options` de lo que se jugó


@dataclass(frozen=True)
class RollDecision:
    """Una tirada tuya con algo que decidir, entera, aunque se registrara paso a paso."""
    number: int
    entry: dict       # esa entrada (hora y dados)
    turn: TurnState   # estado en la primera decisión de la tirada
    end: TurnState    # cómo quedó la tirada al terminar


def _matches(option: Option, entry: dict) -> bool:
    return (
        option.action.piece_id == entry["ficha"]
        and option.steps == entry["pasos"]
        and option.origin == entry["origen"]
        and option.destination == entry["destino"]
        and (option.action.die_num is None) == entry["bono"]
    )


def _total_rotations(data: dict) -> int:
    used = sum(
        e.get("rotadas", 0)
        for e in data.get("jugadas", [])
        if e.get("tipo") == "tirada" and e.get("esMio")
    )
    return max(int(data.get("rotadasMax") or 0), used)


def _replay(session: GameSession, data: dict) -> Iterator[Step]:
    """Aplica cada entrada del diario sobre `session` y comprueba sus eventos."""
    for number, entry in enumerate(data["jugadas"], start=1):
        before = session.turn
        options: Tuple[Option, ...] = ()
        chosen = None
        kind = entry["tipo"]
        if kind == "tirada":
            d1, d2 = entry["dados"]
            rotations = entry.get("rotadas", 0) if entry.get("esMio") else 0
            session.roll(d1, d2, rotations)
        elif kind == "ajuste":
            session.adjust(entry["fichas"], entry["turno"])
        elif kind == "abandono":
            session.abandon(entry["ganador"])
        else:
            options = tuple(session.options())
            chosen = next((i for i, o in enumerate(options) if _matches(o, entry)), None)
            if chosen is None:
                raise ValueError(f"Entrada {number}: la jugada guardada no es legal con el motor actual")
            session.play(options[chosen].action)
        if list(session.last_events) != entry["eventos"]:
            raise ValueError(
                f"Entrada {number}: el motor da {list(session.last_events)} pero se guardó "
                f"{entry['eventos']} (¿cambiaron las reglas desde que se jugó?)"
            )
        # Conserva exactamente los metadatos originales (hora, IA, riesgo) en el diario de la sesión
        session.journal[-1] = dict(entry)
        yield Step(number, entry, before, session.turn, options, chosen)


def walk(data: dict) -> Iterator[Step]:
    session = GameSession(data["empieza"], data["yo"], data.get("bote"), _total_rotations(data))
    return _replay(session, data)


def restore(data: dict) -> GameSession:
    """
    La partida tal como estaba: mismo estado, historial para deshacer y el
    diario guardado con sus anotaciones (IA, medidor, rotadas, horas).
    """
    session = GameSession(data["empieza"], data["yo"], data.get("bote"), _total_rotations(data))
    for _ in _replay(session, data):
        pass
    session.started_at = data["inicio"]
    session.last_events = ()
    return session


def rolls(data: dict) -> List[RollDecision]:
    """
    Tus tiradas con decisión: desde la primera jugada hasta que la tirada
    termina. Una tirada cortada por un ajuste o un abandono no se analiza:
    no se sabe cómo acabó de verdad en la mesa.
    """
    result: List[RollDecision] = []
    roll: Optional[Step] = None
    start: Optional[Step] = None
    for step in walk(data):
        kind = step.entry["tipo"]
        if kind in CUTS:
            roll = start = None
            continue
        if kind == "tirada":
            roll = step
        elif step.entry["esMio"] and start is None:
            start = step
        if start is not None and step.after.pending is None:
            result.append(RollDecision(roll.number, roll.entry, start.before, step.after))
            start = None
    return result