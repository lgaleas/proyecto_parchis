"""Sesión (deshacer/rehacer/abandono), archivo de partidas y cálculos puros de dados y gemas."""

import pytest

from app import archivo
from app.ai.features import DICE_OUTCOMES
from app.ai.gemas import gem_values
from app.ai.rotadas import roll_average, rotation_plan
from app.session import GameSession

VALUES = {(a, b): 0.4 for a, b, _ in DICE_OUTCOMES}


# --- Dados ---

def test_hay_21_tiradas_distintas_que_suman_36():
    assert len(DICE_OUTCOMES) == 21
    assert sum(weight for _, _, weight in DICE_OUTCOMES) == 36
    assert all(weight == (1 if a == b else 2) for a, b, weight in DICE_OUTCOMES)


def test_media_de_valores_constantes():
    assert roll_average(VALUES) == pytest.approx(0.4)


# --- Rotar con gemas ---

def test_sin_tiradas_malas_rotar_no_cambia_nada():
    thresholds, value = rotation_plan(VALUES, (0.03,))
    assert thresholds == pytest.approx((0.03,))
    assert value == pytest.approx(0.4)


def test_rotar_una_tirada_muy_mala_mejora_la_media():
    values = {(a, b): 0.5 for a, b, _ in DICE_OUTCOMES}
    values[(1, 2)] = 0.3
    _, value = rotation_plan(values, (0.01,))
    assert value > roll_average(values)


def test_valor_de_las_gemas():
    assert gem_values(((0.1, 1.0),), 0, 2) == [0.0, 0.0, 0.0]
    assert gem_values(((0.1, 1.0),), 1, 1) == pytest.approx([0.0, 0.1])
    values = gem_values(((0.05, 0.3), (0.1, 0.1)), 20, 2)
    assert values[0] == 0.0
    assert values[0] <= values[1] <= values[2]


# --- Sesión ---

def test_deshacer_y_rehacer():
    session = GameSession("rojo", "rojo")
    session.roll(1, 2)
    assert len(session.journal) == 1
    assert session.turn.game.current_player == "amarillo"

    session.undo()
    assert session.journal == []
    assert session.turn.game.current_player == "rojo"
    assert len(session.redoable) == 1

    session.redo()
    assert len(session.journal) == 1


def test_un_registro_nuevo_descarta_lo_que_se_podia_rehacer():
    session = GameSession("rojo", "rojo")
    session.roll(1, 2)
    session.undo()
    session.roll(3, 6)
    assert session.redoable == []


def test_rotadas_solo_en_tus_tiradas():
    session = GameSession("amarillo", "rojo", None, 2)
    with pytest.raises(ValueError):
        session.roll(1, 2, 1)


def test_rotadas_no_pasan_del_maximo():
    session = GameSession("rojo", "rojo", None, 1)
    with pytest.raises(ValueError):
        session.roll(1, 2, 2)


def test_abandono_cierra_la_partida_y_se_deshace():
    session = GameSession("rojo", "rojo")
    session.abandon("rojo")
    assert session.turn.game.winner == "rojo"
    with pytest.raises(ValueError):
        session.roll(1, 2)
    session.undo()
    assert session.turn.game.winner is None


# --- Archivo de partidas ---

def test_resultado_segun_el_ganador():
    assert archivo.status_of({"yo": "rojo", "ganador": None}) == archivo.OPEN
    assert archivo.status_of({"yo": "rojo", "ganador": "rojo"}) == archivo.WON
    assert archivo.status_of({"yo": "rojo", "ganador": "amarillo"}) == archivo.LOST