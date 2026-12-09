# backend/app/engine/ajuste.py
"""
Ajuste manual del tablero: colocar las fichas donde están de verdad en la
mesa cuando el registro se ha desincronizado y ya no sabes en qué paso.

Se valida lo mismo que garantizan las reglas: cada ficha en un sitio que
su color puede pisar (casa, su recorrido o su pasillo), como mucho dos
fichas por casilla en el camino principal y fichas de distinto color
juntas solo en un seguro (en el pasillo y en la meta pueden coincidir
hasta las 4 fichas del mismo color), y a lo sumo un ganador.

El resultado queda esperando dados del jugador indicado. Los dobles
seguidos y la última ficha movida se olvidan: después de un ajuste no se
sabe cuáles eran.
"""

from typing import Dict, List

from .constants import HOME_RUN_LENGTH, MAIN_PATH_LENGTH, PLAYERS, SAFE_CELLS, START_POSITIONS, path_cells
from .rules import BLOCKADE_SIZE, check_win_condition, get_player_from_piece_id, get_prefix_from_player
from .state import GameState, Piece, Position

HOME = "home"


def _reachable(position: Position, player: str) -> bool:
    """¿Puede estar ahí una ficha de `player`?"""
    if position == HOME:
        return True
    if isinstance(position, int) and not isinstance(position, bool):
        return (
            1 <= position <= MAIN_PATH_LENGTH
            and (position - START_POSITIONS[player]) % MAIN_PATH_LENGTH < path_cells(player)
        )
    if not isinstance(position, str):
        return False
    step = position[1:]
    return position[:1] == get_prefix_from_player(player) and step.isdigit() and 1 <= int(step) <= HOME_RUN_LENGTH


def _check_cells(positions: Dict[str, Position]) -> None:
    crowd: Dict[int, List[str]] = {}
    for piece_id, position in positions.items():
        if isinstance(position, int) and not isinstance(position, bool):
            crowd.setdefault(position, []).append(piece_id)
    for cell, ids in crowd.items():
        if len(ids) > BLOCKADE_SIZE:
            raise ValueError(f"En la casilla {cell} no caben {len(ids)} fichas")
        if len({piece_id[0] for piece_id in ids}) > 1 and cell not in SAFE_CELLS:
            raise ValueError(f"Fichas de distinto color en la casilla {cell}: solo pueden compartir un seguro")


def _placed(pieces: List[Piece], positions: Dict[str, Position]) -> List[Piece]:
    """Las fichas en su nueva posición; las que están en casa ocupan los huecos del nido en orden."""
    slots = iter(range(len(pieces)))
    return [Piece(p.id, positions[p.id], next(slots) if positions[p.id] == HOME else None) for p in pieces]


def arrange(game: GameState, positions: Dict[str, Position], current_player: str) -> GameState:
    """Estado con cada ficha en `positions` (id -> posición) y `current_player` esperando dados."""
    if current_player not in PLAYERS:
        raise ValueError(f"Jugador desconocido: {current_player}")
    if set(positions) != {p.id for p in game.all_pieces()}:
        raise ValueError("Hay que indicar dónde está cada una de las 8 fichas")
    for piece_id, position in positions.items():
        if not _reachable(position, get_player_from_piece_id(piece_id)):
            raise ValueError(f"La ficha {piece_id} no puede estar en {position}")
    _check_cells(positions)

    pieces = {player: _placed(game.player_pieces(player), positions) for player in PLAYERS}
    winners = [player for player in PLAYERS if check_win_condition(pieces[player], player)]
    if len(winners) > 1:
        raise ValueError("Los dos jugadores no pueden tener las 4 fichas en la meta a la vez")
    winner = winners[0] if winners else None
    return GameState(pieces=pieces, current_player=current_player, winner=winner)