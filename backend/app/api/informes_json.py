# backend/app/api/informes_json.py
"""
JSON de los informes para la UI. Aquí solo se transforman registros de
estadisticas/datos.py en datos listos para dibujar; no se lee ni se calcula
nada pesado (eso lo hacen metricas.py y la caché de medidas).
"""

from statistics import median
from typing import Callable, List, Optional, Sequence

from .. import archivo
from ..engine.state import initial_state
from ..estadisticas import metricas as m
from ..estadisticas.datos import MIN_DECISIONS, Game, Roll, average
from ..estadisticas.rival import better_than, category
from ..replay import Step
from ..reportes import mean_margin, proportion_margin
from .serializers import board_json

SIDE_KEYS = ((True, "tu"), (False, "rivales"))
DRIFT_POINTS = 200
TOP = 8


def game_json(g: Game) -> dict:
    measured = g.measured
    return {
        "id": g.id,
        "archivo": g.source,
        "resultado": g.status,
        "inicio": g.started,
        "bote": g.stake,
        "minutos": round(g.minutes),
        "tiradasMias": len(g.side(True)),
        "tiradasRival": len(g.side(False)),
        "comes": g.captures_made,
        "teComen": g.captures_suffered,
        "rotadas": g.rotations,
        "siguiendoIA": m.share(g.followed, g.my_moves) if g.my_moves else None,
        "dadosMios": g.dice_mean(True),
        "dadosRival": g.dice_mean(False),
        "medidorMin": min(g.meter) if g.meter else None,
        "medidorMax": max(g.meter) if g.meter else None,
        "inicioMedidor": g.start,
        "suerteMia": g.luck(True) if measured else None,
        "suerteRival": g.luck(False) if measured else None,
        "suerteNeta": g.net_luck if measured else None,
        "ventaja": g.edge if measured else None,
        "errorMio": g.level(True),
        "errorRival": g.level(False),
        "decisionesRival": len(g.decisions(False)) if measured else None,
    }


def _summary(games: List[Game]) -> dict:
    won, done, low, high = m.win_record(games)
    measured = [g for g in games if g.measured and g.won is not None]
    expected = m.expected_range(measured)
    luck, luck_margin = mean_margin([g.net_luck for g in measured])
    swings = m.swings(games)
    moves = sum(g.my_moves for g in games)
    return {
        "partidas": len(games),
        "ganadas": won,
        "perdidas": done - won,
        "incompletas": len(games) - done,
        "victorias": won / done if done else None,
        "intervalo": [low, high] if done else None,
        "esperadas": list(expected) if expected else None,
        "ventaja": average([g.edge for g in measured]),
        "regalosRival": average([g.errors(False) for g in measured]),
        "suerteNeta": luck if measured else None,
        "suerteMargen": luck_margin if measured else None,
        "tiradasPorPartida": average([len(g.rolls) for g in games]),
        "minutosPorPartida": average([g.minutes for g in games]),
        "comesPorPartida": average([g.captures_made for g in games]),
        "teComenPorPartida": average([g.captures_suffered for g in games]),
        "siguiendoIA": sum(g.followed for g in games) / moves if moves else None,
        "rotadas": sum(g.rotations for g in games),
        "remontadas": swings[0] if swings else None,
        "derrumbes": swings[1] if swings else None,
    }


def _events(rolls: Sequence[Roll], count: int = len(m.DICE_EVENTS)) -> List[dict]:
    rows = []
    for key, (_, hit, p) in zip(m.EVENT_KEYS[:count], m.DICE_EVENTS[:count]):
        rate, z, flag = m.event_rate(rolls, hit, p)
        rows.append({"evento": key, "porcentaje": rate, "esperado": p, "z": z, "alerta": flag})
    return rows


def _dice_side(rolls: List[Roll]) -> dict:
    n = len(rolls)
    faces = m.face_counts(rolls)
    sums = m.sum_counts(rolls)
    mean, z_mean = m.mean_sum(rolls)
    chi = m.chi_square(faces)
    by_home = {
        key: {"tiradas": len(grp), "eventos": _events(grp, 2)}
        for at_home, key in ((True, "conFichasEnCasa"), (False, "sinFichasEnCasa"))
        for grp in ([r for r in rolls if r.at_home == at_home],)
    }
    return {
        "tiradas": n,
        "media": mean,
        "zMedia": z_mean,
        "alertaMedia": m.alert(z_mean, n),
        "caras": [
            {"cara": f, "cuenta": faces[f], "porcentaje": m.share(faces[f], 2 * n), "z": m.z_score(faces[f], 2 * n, m.FACE_RATE)}
            for f in m.FACES
        ],
        "margenCara": proportion_margin(m.FACE_RATE, 2 * n),
        "sumas": [{"suma": s, "cuenta": sums[s], "porcentaje": m.share(sums[s], n)} for s in m.SUMS],
        "chi2": chi,
        "alertaChi2": m.chi_alert(chi, n),
        "eventos": _events(rolls),
        **by_home,
    }


def _dice(games: List[Game]) -> dict:
    mine, rivals = m.dice_rolls(games, True), m.dice_rolls(games, False)
    return {
        "justo": {
            "cara": m.FACE_RATE,
            "media": m.EXPECTED_SUM,
            "limiteChi2": m.CHI2_LIMIT,
            "sumas": [{"suma": s, "porcentaje": m.sum_probability(s)} for s in m.SUMS],
            **{key: p for key, (_, _, p) in zip(m.EVENT_KEYS, m.DICE_EVENTS)},
        },
        "rotadasExcluidas": sum(bool(r.rotations) for r in m.rolls_of(games, True)),
        "tu": _dice_side(mine),
        "rivales": _dice_side(rivals),
        "ambos": _dice_side(mine + rivals),
    }


def _drift_points(rolls: List[Roll], hit: Callable[[Roll], bool], p: float) -> List[dict]:
    points = list(enumerate(m.drift(rolls, hit, p), start=1))
    return [{"tirada": k, "valor": v, "banda": m.drift_band(k, p)} for k, v in m.sample(points, DRIFT_POINTS)]


def _drift(games: List[Game]) -> dict:
    sides = {key: m.dice_rolls(games, mine) for mine, key in SIDE_KEYS}
    return {
        key: {"esperado": p, **{side: _drift_points(rolls, hit, p) for side, rolls in sides.items()}}
        for key, (_, hit, p) in zip(m.EVENT_KEYS[:2], m.DICE_EVENTS[:2])
    }


def _exposure_counts(e: m.Exposures) -> dict:
    return {"exposiciones": e.count, "comidas": e.observed, "esperadas": e.expected, "z": e.z, "alerta": e.verdict}


def _exposure(games: List[Game]) -> Optional[dict]:
    e = m.exposures(games)
    if e is None:
        return None
    return {
        **_exposure_counts(e),
        "imprevistas": e.unforeseen,
        "tramos": [
            {"desde": b.low, "hasta": b.high, "exposiciones": b.count, "previsto": b.predicted, "real": b.real, "bajo": b.interval[0], "alto": b.interval[1]}
            for b in e.bands
        ],
        "porBote": [{"bote": stake, **_exposure_counts(s)} for stake, s in m.exposures_by_stake(games)],
    }


def _band_cell(cell: m.BandCell) -> dict:
    mean, margin, n = cell
    return {"media": mean if n else None, "margen": margin, "tiradas": n, "alerta": n >= m.MIN_BAND_ROLLS and abs(mean) > margin}


def _side_luck(games: List[Game], mine: bool) -> dict:
    mean, margin, alert = m.luck_per_game(games, mine)
    pure, pure_margin, pure_alert = m.luck_per_game(games, mine, pure=True)
    return {
        "total": sum(g.luck(mine) for g in games),
        "porPartida": mean,
        "margen": margin,
        "alerta": alert,
        "pura": pure,
        "puraMargen": pure_margin,
        "puraAlerta": pure_alert,
    }


def _luck(games: List[Game]) -> Optional[dict]:
    measured = [g for g in games if g.measured]
    if not measured:
        return None
    won = [g for g in measured if g.won is True]
    lost = [g for g in measured if g.won is False]
    by_result = []
    for status in archivo.STATUSES:
        values = [g.net_luck for g in measured if g.status == status]
        if values:
            mean, margin = mean_margin(values)
            by_result.append({"resultado": status, "media": mean, "margen": margin, "partidas": len(values)})
    return {
        "partidas": len(measured),
        "porLado": {key: _side_luck(measured, mine) for mine, key in SIDE_KEYS},
        "porResultado": by_result,
        "ganadas": len(won),
        "ganadasConSuerteEnContra": sum(g.net_luck < 0 for g in won),
        "perdidas": len(lost),
        "perdidasConSuerteAFavor": sum(g.net_luck > 0 for g in lost),
        "porTramo": [
            {"desde": low, "hasta": min(high, 1.0), **{key: _band_cell(cells[mine]) for mine, key in SIDE_KEYS}}
            for (low, high, _), (_, cells) in zip(m.BANDS, m.band_luck(measured))
        ],
        "rivalPorBote": [
            {"bote": stake, "partidas": n, "pura": mean, "margen": margin, "alerta": alert}
            for stake, n, mean, margin, alert in m.rival_luck_by_stake(measured)
        ],
    }


def _levels(games: List[Game]) -> Optional[dict]:
    rated = [g for g in games if g.measured and g.level(False) is not None]
    if not rated:
        return None
    theirs = [g.level(False) for g in rated]
    mine = [v for v in (g.level(True) for g in rated) if v is not None]
    return {
        "mio": average(mine),
        "rivalMedia": average(theirs),
        "rivalMediana": median(theirs),
        "rivalMejor": min(theirs),
        "rivalPeor": max(theirs),
        "minimoDecisiones": MIN_DECISIONS,
        "porTercio": [
            {
                "grupo": label,
                "error": average([g.level(False) for g in group]),
                "partidas": len(group),
                "ganadas": sum(g.won for g in group),
                "ventaja": average([g.edge for g in group]),
            }
            for label, group in m.by_rival_level(rated)
        ],
    }


def _stake_json(stake: Optional[int], group: List[Game]) -> dict:
    won, n, low, high = m.win_record(group)
    measured = [g for g in group if g.measured]
    expected = m.expected_range(measured)
    luck, luck_margin = mean_margin([g.net_luck for g in measured])
    mean_stake = average([g.stake for g in group])
    balance = m.balance(group)
    return {
        "bote": stake,
        "partidas": n,
        "ganadas": won,
        "victorias": won / n,
        "intervalo": [low, high],
        "esperadas": list(expected) if expected else None,
        "ventaja": average([g.edge for g in measured]),
        "suerte": luck if measured else None,
        "suerteMargen": luck_margin if measured else None,
        "balance": balance,
        "balancePorPartida": balance / n,
        "esperadoPorPartida": [(2 * e - 1) * mean_stake for e in expected] if expected else None,
        "faltan": m.games_missing(n),
    }


def _coherence(games: List[Game]) -> Optional[dict]:
    rows = m.coherence(games)
    if not rows[0][1][0]:
        return None
    return {
        "grupos": [{"grupo": label, "tiradas": n, "error": error, "sesgo": bias} for label, (n, error, bias) in rows],
        "peores": [
            {"partida": g.id, "hora": r.hora, "pasillo": r.lane, "desfase": r.gap}
            for g, r in m.most(games, lambda r: r.gap, TOP)
        ],
    }


def _rival_rank(game: Game, rivals: List[Game]) -> Optional[dict]:
    if not game.measured:
        return None
    level = game.level(False)
    rank = {"mejorQue": None, "categoria": None, "otrosRivales": len(rivals)}
    if level is not None:
        pool = rivals if any(g.source == game.source for g in rivals) else rivals + [game]
        rank = {"mejorQue": better_than(game, pool), "categoria": category(game, pool), "otrosRivales": len(pool) - 1}
    return {
        "decisiones": len(game.decisions(False)),
        "minimo": MIN_DECISIONS,
        "error": level,
        "erroresRegalados": game.errors(False),
        **rank,
    }


def _replay_step(step: Step) -> dict:
    chosen = step.options[step.chosen] if step.chosen is not None else None
    game = step.after.game
    return {
        **step.entry,
        "numero": step.number,
        "camino": list(chosen.path) if chosen is not None else None,
        "opciones": len(step.options),
        "fichas": board_json(game),
        "jugadorActual": game.current_player,
    }


def statistics(games: List[Game], has_model: bool, measurement: dict) -> dict:
    return {
        "modelo": has_model,
        "medicion": measurement,
        "resumen": _summary(games),
        "evolucion": [
            {"partida": number, "victorias": rate, "bajo": low, "alto": high}
            for number, rate, low, high in m.cumulative_wins(games)
        ],
        "partidas": [game_json(g) for g in games],
        "dados": _dice(games),
        "deriva": _drift(games),
        "exposicion": _exposure(games),
        "suerte": _luck(games),
        "nivel": _levels(games),
        "ganadasVsPerdidas": [
            {"metrica": key, "ganadas": won, "perdidas": lost} for key, won, lost in m.won_vs_lost(games)
        ],
        "botes": [_stake_json(stake, group) for stake, group in m.stake_groups(games)],
        "partidasPorBote": m.MIN_GAMES_PER_STAKE,
        "coherencia": _coherence(games),
        "tiradasClave": [
            {"partida": g.id, "hora": r.hora, "mia": r.mine, "dados": list(r.dice), "suerte": r.luck}
            for g, r in m.most(games, lambda r: r.luck, TOP)
        ],
    }


def game_detail(game: Game, rivals: List[Game], analysis: Optional[list]) -> dict:
    trace = m.edge_trace(game)
    return {
        **game_json(game),
        "medidor": list(game.meter),
        "tiradas": [
            {
                "numero": number,
                "hora": r.hora,
                "mia": r.mine,
                "dados": list(r.dice),
                "rotadas": r.rotations,
                "decidida": r.decided,
                "importante": r.choice,
                "antes": r.before,
                "suerte": r.luck,
                "error": r.error,
                "ventajaAcumulada": edge if game.measured else None,
            }
            for number, (r, edge) in enumerate(zip(game.rolls, trace), start=1)
        ],
        "rival": _rival_rank(game, rivals),
        "analisis": analysis,
    }


def replay(data: dict, game_id: str, steps: List[Step]) -> dict:
    start = steps[0].before.game if steps else initial_state(data["empieza"])
    return {
        "id": data.get("id", game_id),
        "yo": data["yo"],
        "empieza": data["empieza"],
        "ganador": data.get("ganador"),
        "inicio": data["inicio"],
        "bote": data.get("bote"),
        "inicial": board_json(start),
        "pasos": [_replay_step(s) for s in steps],
    }