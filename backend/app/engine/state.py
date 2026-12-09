# backend/app/engine/state.py
"""
Representación pura del estado del juego. GameState es inmutable: cada
jugada produce un estado nuevo, lo que hace trivial deshacer (basta
guardar los anteriores) y simular miles de partidas.

Rendimiento: el motor crea cientos de miles de estados por segundo. Para
eso no usa dataclasses.replace (genérica y lenta: era ~17 % del autojuego)
sino evolve() y with_pieces(), que llaman directamente al constructor.
"""

from dataclasses import dataclass
from typing import Dict, List, Optional, Union

from .constants import PIECES_PER_PLAYER, PLAYER_PREFIX, PLAYERS

# int = casilla 1..68 · "home" = nido · "R3" = casilla 3 del pasillo final
Position = Union[int, str]


@dataclass(frozen=True)
class Piece:
    id: str
    position: Position
    home_slot: Optional[int]


@dataclass(frozen=True)
class GameState:
    pieces: Dict[str, List[Piece]]  # {"rojo": [...], "amarillo": [...]}
    current_player: str
    consecutive_doubles: int = 0
    # Sobrevive entre tiradas: el castigo del tercer doble necesita saber
    # qué ficha se movió en las tiradas anteriores.
    last_moved_piece_id: Optional[str] = None
    winner: Optional[str] = None

    @property
    def is_game_over(self) -> bool:
        return self.winner is not None

    def player_pieces(self, player: str) -> List[Piece]:
        return self.pieces[player]

    def all_pieces(self) -> List[Piece]:
        return [piece for player in PLAYERS for piece in self.pieces[player]]

    def opponent(self, player: str) -> str:
        return PLAYERS[1] if player == PLAYERS[0] else PLAYERS[0]

    def with_pieces(self, player: str, new_pieces: List[Piece]) -> "GameState":
        updated = dict(self.pieces)
        updated[player] = new_pieces
        return GameState(updated, self.current_player, self.consecutive_doubles, self.last_moved_piece_id, self.winner)


def evolve(game: GameState, **changes) -> GameState:
    """Lo mismo que dataclasses.replace(game, ...), sin su maquinaria genérica."""
    get = changes.get
    return GameState(
        get("pieces", game.pieces),
        get("current_player", game.current_player),
        get("consecutive_doubles", game.consecutive_doubles),
        get("last_moved_piece_id", game.last_moved_piece_id),
        get("winner", game.winner),
    )


def initial_state(first_player: str = PLAYERS[0]) -> GameState:
    if first_player not in PLAYERS:
        raise ValueError(f"Jugador desconocido: {first_player}")
    pieces = {
        player: [
            Piece(id=f"{PLAYER_PREFIX[player]}{i + 1}", position="home", home_slot=i)
            for i in range(PIECES_PER_PLAYER)
        ]
        for player in PLAYERS
    }
    return GameState(pieces=pieces, current_player=first_player)