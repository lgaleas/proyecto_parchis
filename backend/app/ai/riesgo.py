# backend/app/ai/riesgo.py
"""
Riesgo de que el rival coma cada ficha tuya en su próximo TURNO entero,
jugado con el motor: bonos de 10 y 20 encadenados, salidas con 5, bloqueos
que se abren, tiradas extra tras un doble y tercer doble.

Por ficha, no por casilla: si hay dos fichas tuyas en la misma casilla (solo
pasa en la salida del rival) y el rival solo puede comerse una, cada una
cuenta la mitad. Mide lo que el rival PUEDE comer si juega para comerla: un
rival que no siempre come te come menos que esto.
"""

import threading
from collections import Counter
from dataclasses import replace
from typing import Dict, Hashable

from ..engine.constants import PLAYERS
from ..engine.engine import MAX_CONSECUTIVE_DOUBLES, roll_dice
from ..engine.state import GameState
from .amenazas import DICE_OUTCOMES, DIRECT_REACH, capture_reach, exposed
from .jugadas import roll_ends

CACHE_SIZE = 100_000
_cache: Dict[Hashable, Dict[int, float]] = {}
_lock = threading.RLock()


def _key(game: GameState) -> Hashable:
    layout = tuple(tuple(sorted(str(p.position) for p in game.player_pieces(pl))) for pl in PLAYERS)
    return game.current_player, game.consecutive_doubles, layout


def _cells(game: GameState, player: str) -> Counter:
    return Counter(p.position for p in game.player_pieces(player) if isinstance(p.position, int))


def _risk(game: GameState, rival: str) -> Dict[int, float]:
    """Casilla -> P(que el rival pueda comer cada ficha tuya de esa casilla en su turno)."""
    key = _key(game)
    with _lock:
        cached = _cache.get(key)
    if cached is not None:
        return cached

    player = game.opponent(rival)
    mine = Counter(exposed(game, player).values())
    totals = dict.fromkeys(mine, 0.0)
    reach = capture_reach(game, player, mine)
    rolls_left = MAX_CONSECUTIVE_DOUBLES - game.consecutive_doubles
    if mine and reach.within(DIRECT_REACH * rolls_left):
        for d1, d2, weight in DICE_OUTCOMES:
            double = d1 == d2
            if not double and not reach.roll(d1, d2):
                continue
            best = dict.fromkeys(mine, 0.0)
            for end in roll_ends(roll_dice(game, d1, d2)):
                left = _cells(end.game, player)
                goes_on = double and not end.game.is_game_over and end.game.current_player == rival
                later = _risk(end.game, rival) if goes_on else {}
                for cell, count in mine.items():
                    stays = left[cell]
                    share = (count - stays + stays * later.get(cell, 0.0)) / count
                    if share > best[cell]:
                        best[cell] = share
            for cell, share in best.items():
                totals[cell] += weight * share
        totals = {cell: value / 36 for cell, value in totals.items()}

    with _lock:
        if len(_cache) >= CACHE_SIZE:
            _cache.clear()
        _cache[key] = totals
    return totals


def exact_capture_risk(game: GameState, player: str) -> Dict[str, float]:
    """P(que el rival pueda comer cada ficha de `player` en su próximo turno)."""
    rival = game.opponent(player)
    risk = {p.id: 0.0 for p in game.player_pieces(player)}
    if game.is_game_over:
        return risk
    if game.current_player != rival:
        game = replace(game, current_player=rival, consecutive_doubles=0, last_moved_piece_id=None)
    by_cell = _risk(game, rival)
    for piece in game.player_pieces(player):
        if isinstance(piece.position, int):
            risk[piece.id] = by_cell.get(piece.position, 0.0)
    return risk