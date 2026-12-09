"""Reglas del motor (app/engine): salidas, capturas, bloqueos, dobles, pasillo, meta y ajuste manual."""

from collections import Counter

import pytest

from app.engine.ajuste import arrange
from app.engine.engine import Action, roll_dice, play
from app.engine.rules import check_win_condition, landing
from app.engine.state import Piece, evolve, initial_state

ALL_HOME = {f"{prefix}{n}": "home" for prefix in "RY" for n in range(1, 5)}


def make_game(positions, player="rojo", **changes):
    """Partida con las fichas indicadas (el resto en casa) y `player` esperando dados."""
    game = arrange(initial_state(player), {**ALL_HOME, **positions}, player)
    return evolve(game, **changes) if changes else game


def position_of(game, piece_id):
    return next(p.position for p in game.all_pieces() if p.id == piece_id)


def at_home(game, player):
    return sum(p.position == "home" for p in game.player_pieces(player))


# --- Estado inicial y tiradas inválidas ---

def test_estado_inicial():
    game = initial_state("rojo")
    assert len(game.all_pieces()) == 8
    assert all(p.position == "home" for p in game.all_pieces())
    assert game.current_player == "rojo"
    assert not game.is_game_over


def test_jugador_desconocido():
    with pytest.raises(ValueError):
        initial_state("verde")


def test_dados_fuera_de_rango():
    game = initial_state("rojo")
    with pytest.raises(ValueError):
        roll_dice(game, 7, 1)
    with pytest.raises(ValueError):
        roll_dice(game, 0, 3)


def test_no_se_tira_en_una_partida_terminada():
    game = make_game({"R1": "R8", "R2": "R8", "R3": "R8", "R4": "R8"})
    assert game.winner == "rojo"
    with pytest.raises(ValueError):
        roll_dice(game, 1, 2)


# --- Salir de casa ---

def test_sin_cinco_ni_suma_cinco_no_se_sale_y_pasa_el_turno():
    turn = roll_dice(initial_state("rojo"), 1, 2)
    assert at_home(turn.game, "rojo") == 4
    assert turn.game.current_player == "amarillo"


def test_un_cinco_saca_ficha_y_el_otro_dado_la_mueve():
    turn = roll_dice(initial_state("rojo"), 5, 3)
    assert "SACAR:R1" in turn.events
    assert position_of(turn.game, "R1") == 4  # sale a la casilla 1 y avanza 3
    assert at_home(turn.game, "rojo") == 3
    assert turn.game.current_player == "amarillo"


def test_suma_cinco_saca_una_ficha():
    turn = roll_dice(initial_state("rojo"), 1, 4)
    assert position_of(turn.game, "R1") == 1
    assert at_home(turn.game, "rojo") == 3


def test_doble_cinco_saca_dos_fichas_y_mantiene_el_turno():
    turn = roll_dice(initial_state("rojo"), 5, 5)
    assert at_home(turn.game, "rojo") == 2
    assert turn.game.current_player == "rojo"
    assert turn.game.consecutive_doubles == 1


def test_con_dos_fichas_propias_en_la_salida_no_se_saca_otra():
    game = make_game({"R1": 1, "R2": 1})
    turn = roll_dice(game, 5, 3)
    assert at_home(turn.game, "rojo") == 2
    assert turn.pending is not None  # hay que elegir cómo mover R1/R2


def test_salida_ocupada_por_dos_rivales_los_captura():
    game = make_game({"Y1": 1, "Y2": 1})
    turn = roll_dice(game, 5, 2)
    assert any(event.startswith("CAPTURA_SALIDA") for event in turn.events)
    assert at_home(turn.game, "amarillo") == 3
    assert at_home(turn.game, "rojo") == 3


# --- Dobles ---

def test_un_doble_mueve_con_los_dos_dados_y_conserva_el_turno():
    turn = roll_dice(make_game({"R1": 10}), 6, 6)
    assert position_of(turn.game, "R1") == 22
    assert turn.game.current_player == "rojo"
    assert turn.game.consecutive_doubles == 1


def test_una_tirada_no_doble_reinicia_los_dobles():
    game = make_game({"R1": 10}, consecutive_doubles=2)
    turn = roll_dice(game, 1, 2)
    assert turn.game.consecutive_doubles == 0


def test_tercer_doble_manda_a_casa_la_ultima_ficha_movida():
    game = make_game({"R1": 10, "R2": 20}, consecutive_doubles=2, last_moved_piece_id="R1")
    turn = roll_dice(game, 3, 3)
    assert turn.finished
    assert "TRIPLE_DOBLE" in turn.events
    assert "CASTIGO:R1" in turn.events
    assert position_of(turn.game, "R1") == "home"
    assert position_of(turn.game, "R2") == 20
    assert turn.game.current_player == "amarillo"
    assert turn.game.consecutive_doubles == 0


def test_tercer_doble_no_castiga_si_la_ficha_ya_esta_en_el_pasillo():
    game = make_game({"R1": "R3"}, consecutive_doubles=2, last_moved_piece_id="R1")
    turn = roll_dice(game, 3, 3)
    assert "TRIPLE_DOBLE" in turn.events
    assert not any(event.startswith("CASTIGO") for event in turn.events)
    assert position_of(turn.game, "R1") == "R3"
    assert turn.game.current_player == "amarillo"


# --- Capturas y casillas seguras ---

def test_captura_da_bono_de_20():
    game = make_game({"R1": 10, "Y1": 12})
    turn = roll_dice(game, 2, 4)
    action = Action("R1", 1)  # usar el primer dado (2): cae en la 12
    assert turn.pending is not None
    turn = play(turn, action)
    assert "CAPTURA:Y1" in turn.events
    assert "MOVER:R1:20" in turn.events
    assert at_home(turn.game, "amarillo") == 4


def test_no_se_captura_en_casilla_segura():
    game = make_game({"R1": 6, "Y1": 8})  # la 8 es segura
    turn = roll_dice(game, 2, 4)
    turn = play(turn, Action("R1", 1))  # cae en la 8, junto a la ficha rival
    assert not any(event.startswith("CAPTURA") for event in turn.events)
    assert position_of(turn.game, "Y1") == 8


# --- Bloqueos, pasillo y meta ---

def test_un_bloqueo_no_se_pisa_ni_se_atraviesa():
    piece = Piece("R1", 10, None)
    crowd = Counter({12: 2})
    assert landing(piece, 1, crowd) == 11
    assert landing(piece, 2, crowd) is None  # caer en el bloqueo
    assert landing(piece, 3, crowd) is None  # atravesarlo


def test_ficha_bloqueada_no_se_mueve_y_pasa_el_turno():
    game = make_game({"R1": 10, "Y1": 12, "Y2": 12})
    turn = roll_dice(game, 3, 4)
    assert position_of(turn.game, "R1") == 10
    assert turn.game.current_player == "amarillo"


def test_entrada_al_pasillo_de_cada_color():
    assert landing(Piece("R1", 64, None), 1, Counter()) == "R1"
    assert landing(Piece("Y1", 30, None), 1, Counter()) == "Y1"
    assert landing(Piece("Y1", 68, None), 1, Counter()) == 1  # el recorrido amarillo da la vuelta


def test_en_el_pasillo_hace_falta_tiro_exacto():
    piece = Piece("R1", "R6", None)
    assert landing(piece, 2, Counter()) == "R8"
    assert landing(piece, 3, Counter()) is None


def test_una_ficha_en_casa_no_avanza():
    assert landing(Piece("R1", "home", None), 3, Counter()) is None


def test_condicion_de_victoria():
    pieces = [Piece(f"R{n}", "R8", None) for n in range(1, 5)]
    assert check_win_condition(pieces, "rojo")
    pieces[0] = Piece("R1", "R7", None)
    assert not check_win_condition(pieces, "rojo")


def test_llegar_con_la_ultima_ficha_a_la_meta_gana():
    game = make_game({"R1": "R8", "R2": "R8", "R3": "R8", "R4": "R5"})
    turn = roll_dice(game, 3, 1)
    assert turn.pending is not None
    turn = play(turn, Action("R4", 1))  # +3: R5 -> R8
    assert turn.game.winner == "rojo"
    assert turn.game.is_game_over


# --- Ajuste manual del tablero ---

def test_ajuste_acepta_dos_colores_en_un_seguro():
    game = make_game({"R1": 8, "Y1": 8})
    assert position_of(game, "R1") == 8
    assert position_of(game, "Y1") == 8


def test_ajuste_rechaza_dos_colores_fuera_de_un_seguro():
    with pytest.raises(ValueError):
        make_game({"R1": 10, "Y1": 10})


def test_ajuste_rechaza_tres_fichas_en_una_casilla():
    with pytest.raises(ValueError):
        make_game({"R1": 10, "R2": 10, "R3": 10})


def test_ajuste_rechaza_el_pasillo_de_otro_color():
    with pytest.raises(ValueError):
        make_game({"Y1": "R3"})


def test_ajuste_exige_las_ocho_fichas():
    with pytest.raises(ValueError):
        arrange(initial_state("rojo"), {"R1": 10}, "rojo")