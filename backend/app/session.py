# backend/app/session.py
"""
Una partida en curso con historial para deshacer y rehacer, y un diario
de lo que pasó (tiradas, jugadas, ajustes manuales del tablero y
abandonos). La usa la API (app/api/routes.py): ninguna toca el motor directamente, así "cuándo se
puede tirar, jugar, ajustar, abandonar, deshacer o rehacer" vive en un solo sitio.

Deshacer no borra nada para siempre: lo deshecho se puede rehacer hasta
que se registre algo nuevo (entonces se descarta, como en un editor).

Abandono: si alguien sale de la mesa, la partida se cierra con el ganador
indicado (quien se quedó). Es un registro más: se deshace como cualquiera.

Rotadas: solo se registran en tus tiradas y nunca más de las que te quedan.
Las horas van en hora de Ecuador (app/horas.py).
"""

from dataclasses import dataclass, replace
from typing import Dict, List, Optional, Sequence, Tuple

from .engine import engine
from .engine.ajuste import arrange
from .engine.constants import PLAYERS
from .engine.engine import Action, TurnState
from .engine.rules import DiceUsed, DiceValues, move_piece_on_board
from .engine.state import GameState, Position, initial_state
from .horas import now


@dataclass(frozen=True)
class Option:
    """Una jugada posible, con lo necesario para mostrarla: de dónde a dónde va y por dónde pasa."""
    index: int
    action: Action
    steps: int
    origin: Position
    destination: Position
    captured_id: Optional[str]
    path: Tuple[Position, ...]  # casillas que recorre, sin el origen y con el destino


def _waiting_for_dice(game: GameState) -> TurnState:
    return TurnState(
        game=game,
        dice_values=DiceValues(0, 0),
        dice_used=DiceUsed(True, True),
        pending=None,
        finished=True,
        events=(),
    )


def options_for(turn: TurnState) -> List[Option]:
    """Opciones de cualquier turno (también hipotético, p. ej. al calcular el plan)."""
    game = turn.game
    pieces = game.player_pieces(game.current_player)
    options = []
    for index, action in enumerate(engine.legal_actions(turn)):
        steps = engine.action_steps(turn, action)
        origin = next(p for p in pieces if p.id == action.piece_id).position
        result = move_piece_on_board(pieces, action.piece_id, steps, game.all_pieces())
        destination = next(p for p in result.updated_pieces if p.id == action.piece_id).position
        options.append(Option(index, action, steps, origin, destination, result.captured_id, tuple(result.path)))
    return options


class GameSession:
    def __init__(
        self,
        first_player: str,
        me: Optional[str] = None,
        stake: Optional[int] = None,
        max_rotations: int = 0,
    ):
        if first_player not in PLAYERS:
            raise ValueError(f"Jugador desconocido: {first_player}")
        if me is not None and me not in PLAYERS:
            raise ValueError(f"Jugador desconocido: {me}")
        if stake is not None and stake <= 0:
            raise ValueError("El bote debe ser mayor que 0")
        if max_rotations < 0:
            raise ValueError("Las rotadas máximas no pueden ser negativas")

        self.me = me  # asiento del usuario: solo a él se le calculan consejos
        self.first_player = first_player
        self.stake = stake  # bote de la mesa (lo que se lleva el ganador), si se indicó
        self.max_rotations = max_rotations  # rotadas que decides gastar como máximo en la partida
        self.started_at = now()
        self.turn: TurnState = _waiting_for_dice(initial_state(first_player))
        self.last_events: Tuple[str, ...] = ()
        # Una entrada por cada tirada, jugada, ajuste o abandono; deshacer quita la última
        self.journal: List[dict] = []
        self._history: List[TurnState] = []
        # Lo deshecho, para rehacerlo: (estado tras el registro, registro); el último es el próximo
        self._future: List[Tuple[TurnState, dict]] = []

    @property
    def awaiting_roll(self) -> bool:
        return self.turn.pending is None and not self.turn.game.is_game_over

    @property
    def can_undo(self) -> bool:
        return bool(self._history)

    @property
    def redoable(self) -> List[dict]:
        """Registros deshechos que se pueden rehacer, del próximo al más lejano."""
        return [entry for _, entry in reversed(self._future)]

    @property
    def rotations_used(self) -> int:
        """Rotadas que has hecho: salen del diario, así deshacer y rehacer las corrigen solas."""
        return sum(e.get("rotadas", 0) for e in self.journal if e["tipo"] == "tirada" and e["esMio"])

    @property
    def rotations_left(self) -> int:
        return max(0, self.max_rotations - self.rotations_used)

    @property
    def actions(self) -> Tuple[Action, ...]:
        return engine.legal_actions(self.turn)

    def options(self) -> List[Option]:
        return options_for(self.turn)

    def action_at(self, index: int) -> Action:
        actions = self.actions
        if not 0 <= index < len(actions):
            raise ValueError(f"Índice fuera de rango: hay {len(actions)} opciones")
        return actions[index]

    def roll(self, dice1: int, dice2: int, rotations: int = 0) -> Tuple[str, ...]:
        """Devuelve los eventos que produjo la tirada. `rotations` = gemas gastadas hasta llegar a estos dados."""
        if not self.awaiting_roll:
            raise ValueError("Ahora no toca tirar: hay una decisión pendiente o la partida terminó")
        if rotations < 0:
            raise ValueError("Las rotadas no pueden ser negativas")
        if rotations and self.turn.game.current_player != self.me:
            raise ValueError("Solo se registran rotadas en tus tiradas")
        if rotations > self.rotations_left:
            raise ValueError(f"Solo te quedan {self.rotations_left} rotadas")
        extra = {"rotadas": rotations} if rotations else {}
        entry = self._entry("tirada", dados=[dice1, dice2], **extra)
        return self._advance(engine.roll_dice(self.turn.game, dice1, dice2), keep_events=False, entry=entry)

    def play(self, action: Action, note: Optional[dict] = None) -> Tuple[str, ...]:
        """Devuelve solo los eventos nuevos que produjo la jugada. `note` se guarda en el diario."""
        option = next((o for o in self.options() if o.action == action), None)
        if option is None:
            raise ValueError(f"Jugada no válida: {action}")
        entry = self._entry(
            "jugada",
            dados=[self.turn.dice_values.dice1, self.turn.dice_values.dice2],
            ficha=action.piece_id,
            origen=option.origin,
            destino=option.destination,
            pasos=option.steps,
            bono=action.die_num is None,
            captura=option.captured_id,
            **(note or {}),
        )
        return self._advance(engine.play(self.turn, action), keep_events=True, entry=entry)

    def follow(self, steps: Sequence[Tuple[Action, dict]]) -> Tuple[str, ...]:
        """Juega seguidas las jugadas dadas de forma atómica (si un paso falla, revierte la tirada)."""
        if self.turn.pending is None:
            raise ValueError("No hay ninguna decisión pendiente")
        if not steps:
            raise ValueError("No hay pasos que seguir en el plan")

        saved_turn = self.turn
        saved_events = self.last_events
        saved_journal = list(self.journal)
        saved_history = list(self._history)
        saved_future = list(self._future)

        start = len(self.turn.events)
        try:
            for action, note in steps:
                self.play(action, note)
        except Exception:
            self.turn = saved_turn
            self.last_events = saved_events
            self.journal = saved_journal
            self._history = saved_history
            self._future = saved_future
            raise

        self.last_events = self.turn.events[start:]
        return self.last_events

    def adjust(self, positions: Dict[str, Position], current_player: str) -> Tuple[str, ...]:
        """
        Coloca las fichas a mano y deja a `current_player` esperando dados.
        Corta la tirada que hubiera a medias. Queda en el diario y se deshace
        como cualquier otro registro.
        """
        game = arrange(self.turn.game, positions, current_player)
        entry = self._entry("ajuste", fichas=dict(positions), turno=current_player)
        return self._advance(_waiting_for_dice(game), keep_events=False, entry=entry)

    def abandon(self, winner: str) -> Tuple[str, ...]:
        """
        Cierra la partida porque alguien salió de la mesa: gana `winner` (quien
        se quedó). Corta la tirada que hubiera a medias. Se puede deshacer.
        """
        if self.turn.game.is_game_over:
            raise ValueError("La partida ya terminó")
        if winner not in PLAYERS:
            raise ValueError(f"Jugador desconocido: {winner}")
        entry = self._entry("abandono", ganador=winner)
        game = replace(self.turn.game, winner=winner)
        return self._advance(_waiting_for_dice(game), keep_events=False, entry=entry)

    def annotate(self, **fields) -> None:
        """Añade datos a la última entrada del diario (p. ej. la probabilidad de ganar tras ella)."""
        if self.journal:
            self.journal[-1].update(fields)

    def undo(self) -> bool:
        """Quita el último registro; queda guardado para poder rehacerlo."""
        if not self._history:
            return False
        self._future.append((self.turn, self.journal.pop()))
        self.turn = self._history.pop()
        self.last_events = ()
        return True

    def redo(self) -> bool:
        """Vuelve a poner el último registro deshecho, tal cual estaba."""
        if not self._future:
            return False
        turn, entry = self._future.pop()
        self._history.append(self.turn)
        self.turn = turn
        self.journal.append(entry)
        self.last_events = tuple(entry["eventos"])
        return True

    def _entry(self, kind: str, **fields) -> dict:
        player = self.turn.game.current_player
        return {"hora": now(), "tipo": kind, "jugador": player, "esMio": player == self.me, **fields}

    def _advance(self, new_turn: TurnState, keep_events: bool, entry: dict) -> Tuple[str, ...]:
        already_seen = len(self.turn.events) if keep_events else 0
        self._history.append(self.turn)
        self._future.clear()  # un registro nuevo descarta lo que se podía rehacer
        self.turn = new_turn
        self.last_events = new_turn.events[already_seen:]
        entry["eventos"] = list(self.last_events)
        self.journal.append(entry)
        return self.last_events