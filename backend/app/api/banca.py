# backend/app/api/banca.py
"""
Gestión de banca para la UI (la lógica está en estadisticas/banca.py y
estadisticas/disciplina.py):

    GET /informes/banca            plan, disciplina y mínimo del día con tus ajustes (al momento: no usa la red)
    PUT /informes/banca/ajustes    guarda tus monedas, botes y si juegas con gemas, y devuelve el plan

p sale del RESULTADO guardado de cada partida (ganador y bote del JSON),
SIN rejugarla. Se recuerda por fecha del archivo. Solo cuentan las
terminadas: una partida abandonada se cierra con su ganador
(POST /partidas/{id}/abandonar); la que sigue abierta no cuenta.

Monedas vivas: `ajustes.monedas` son tus monedas ACTUALES = las que
escribiste + el balance de las partidas terminadas desde entonces. Se
actualizan solas al ganar o perder. Si al guardar envías ese mismo número,
no se reinicia nada; si lo cambias (compraste, te regalaron...), la cuenta
empieza de nuevo desde ese número y esa hora.

Lo que la UI recibe ya decidido:
- `veredicto` y `estado` de cada bote (incluido "vetado");
- `disciplina`: qué hacer AHORA. `estado` = "jugar" · "subir" · "bajar" ·
  "pausa" · "parar_hoy" · "no_jugar" · "cerrar_pendiente"; `bote`,
  `anterior`, `tope`, `esperaHasta`/`esperaMinutos`, `pendientes`, `motivos`
  ("pendiente", "perdida_sesion", "racha", "tope", "banca", "veto") con sus
  números y `dia` (mínimo del día, null sin ventaja).
- `disciplina.dia`: SOLO una meta, nunca detiene. `estado` = "jugando"
  (falta `faltanMonedas` y/o `faltanPartidas`) · "cumplida" (monto y
  partidas mínimas hechos: se puede seguir; `extra` = lo ganado de más).
  El día se reinicia a medianoche (hora de Ecuador).
Monedas siempre enteras; probabilidades y crecimientos como fracción.
"""

import math
import os
import threading
from dataclasses import replace
from datetime import datetime
from typing import Dict, List, Optional, Tuple

from fastapi import APIRouter

from .. import archivo, horas
from ..estadisticas import banca, disciplina
from ..reportes import game_paths
from .schemas import BankrollRequest

router = APIRouter(prefix="/informes/banca", tags=["banca"])
SEED = 0  # simulación reproducible: los números no bailan al recargar
_results: Dict[str, Tuple[float, banca.Result]] = {}  # ruta -> (fecha del archivo, resultado)
_lock = threading.Lock()


def _result(path: str) -> banca.Result:
    mtime = os.path.getmtime(path)
    with _lock:
        cached = _results.get(path)
    if cached is None or cached[0] != mtime:
        data = archivo.load(path)
        status = archivo.status_of(data)
        entries = data.get("jugadas", [])
        result = banca.Result(
            stake=data.get("bote") or None,  # un bote de 0 (partidas antiguas) es "sin bote"
            won=None if status == archivo.OPEN else status == archivo.WON,
            rotated=any(entry.get("rotadas") for entry in entries),
            started=data.get("inicio"),
            ended=entries[-1]["hora"] if entries else None,
            open=status == archivo.OPEN,
            id=data.get("id"),
        )
        cached = (mtime, result)
        with _lock:
            _results[path] = cached
    return cached[1]


def _games() -> List[banca.Result]:
    """Resultado de cada partida guardada (las ilegibles se saltan). Olvida las rutas que ya no existen."""
    paths = game_paths([], include_open=True)
    with _lock:
        for gone in set(_results) - set(paths):
            del _results[gone]
    found = []
    for path in paths:
        try:
            found.append(_result(path))
        except (OSError, ValueError, KeyError):
            continue
    return found


def _coins(value: Optional[float]) -> Optional[int]:
    """Monedas enteras; la banca necesaria es un mínimo: se redondea hacia arriba."""
    return None if value is None else math.ceil(value)


def _row_json(plan: banca.Plan, row: banca.StakeRow) -> dict:
    s = row.simulation
    required = _coins(row.required)
    return {
        "bote": row.stake,
        "estado": plan.status(row),
        "ganadas": row.wins,
        "perdidas": row.losses,
        "media": row.posterior.mean,
        "fraccion": row.fraction,
        "banca": required,
        "faltan": None if required is None else max(0, required - plan.coins),
        "ruina": s.ruin,
        "mediana": round(s.median),
        "peor10": round(s.worst),
    }


def _day_json(day: Optional[disciplina.DayPlan]) -> Optional[dict]:
    if day is None:
        return None
    return {
        "fecha": day.day.isoformat(),
        "estado": day.status,
        "bote": day.stake,
        "p": day.p,
        "monedasInicio": day.start_coins,
        "meta": day.goal,
        "metaCumplida": day.coins_done,
        "balanceHoy": day.balance,
        "faltanMonedas": day.coins_left,
        "faltanVictorias": day.wins_left,
        "extra": day.extra,
        "partidasMinimas": day.games,
        "partidasCumplidas": day.games_done,
        "partidasHoy": day.played,
        "faltanPartidas": day.games_left,
        "sinBoteHoy": day.unstaked,
        "crecimiento": day.growth,
        "probPositivo": day.positive,
        "proyeccion": day.projection,
        "proyeccionDias": disciplina.PROJECTION_DAYS,
        "diasMedidos": day.days,
    }


def _discipline_json(advice: disciplina.Advice, now: datetime) -> dict:
    s = advice.session
    wait = advice.wait_until
    return {
        "estado": advice.state,
        "bote": advice.stake,
        "anterior": advice.previous,
        "tope": advice.ceiling,
        "esperaHasta": wait.isoformat(timespec="minutes") if wait else None,
        "esperaMinutos": math.ceil((wait - now).total_seconds() / 60) if wait else None,
        "motivos": list(advice.reasons),
        "pendientes": [
            {"partida": p.id, "bote": p.stake, "ultima": p.last.isoformat(timespec="minutes"), "enCurso": p.playing}
            for p in advice.pending
        ],
        "sesion": {
            "partidas": len(s.games),
            "ganadas": s.wins,
            "perdidas": s.losses,
            "balance": s.balance,
            "racha": s.streak,
            "monedasInicio": s.start_coins,
            "caida": s.drop,
        } if s.games else None,
        "dia": _day_json(advice.day),
        "reglas": {
            "racha": disciplina.LOSS_STREAK,
            "pausaMinutos": int(disciplina.COOL_DOWN.total_seconds() // 60),
            "stopLoss": disciplina.STOP_LOSS,
            "descansoHoras": int(disciplina.REST.total_seconds() // 3600),
            "sesionHoras": int(disciplina.SESSION_GAP.total_seconds() // 3600),
            "enCursoMinutos": int(disciplina.IN_PROGRESS.total_seconds() // 60),
            "vetoPartidas": disciplina.MIN_STAKE_GAMES,
            "vetoProbabilidad": disciplina.BAD_STAKE,
            "vetoDias": disciplina.VETO.days,
            "diasHistorial": disciplina.DAY_HISTORY,
        },
    }


def _plan_json(settings: banca.Settings, games: List[banca.Result]) -> dict:
    now = datetime.fromisoformat(horas.now())
    advice = disciplina.advise(games, settings, now, SEED)
    plan = advice.plan
    rec = plan.recommended
    money = advice.bankroll
    excluded = 0 if settings.gems else sum(g.rotated for g in games if g.won is not None)
    return {
        "veredicto": plan.verdict,
        "ajustes": {"monedas": money.coins, "botes": list(settings.stakes), "gemas": settings.gems},
        "gemas": settings.gems,
        "excluidas": excluded,
        "monedas": {
            "guardadas": money.saved,
            "fecha": money.since,
            "balance": money.balance,
            "partidas": money.games,
            "estimadas": money.coins,
        },
        "disciplina": _discipline_json(advice, now),
        "metodo": {"kelly": banca.KELLY_SHARE, "previo": banca.PRIOR_GAMES, "prueba": banca.TRIAL_SHARE},
        "global": {
            "ganadas": plan.wins,
            "perdidas": plan.losses,
            "intervalo": list(plan.interval) if plan.interval else None,
            "media": plan.total.mean,
        },
        "simulacion": {"partidas": banca.SIM_GAMES, "caminos": banca.SIM_PATHS},
        "botes": [_row_json(plan, r) for r in plan.rows],
        "recomendado": rec.stake if rec else None,
        "prueba": plan.trial.stake if plan.trial else None,
        "subir": {"bote": plan.up.stake, "banca": _coins(plan.up.required)} if plan.up else None,
        "bajar": {
            "bote": plan.fallback.stake if plan.fallback else None,
            "umbral": _coins(rec.required),
        } if rec else None,
    }


@router.get("")
def ver_banca():
    settings = banca.load()
    if settings.coins_at is None:
        # Sin fecha, la banca viva no sabe desde cuándo sumar: empieza ahora
        settings = replace(settings, coins_at=horas.now())
        banca.save(settings)
    return _plan_json(settings, _games())


@router.put("/ajustes")
def guardar_ajustes(body: BankrollRequest):
    previous = banca.load()
    games = _games()
    live = disciplina.bankroll(games, previous).coins
    settings = banca.Settings.from_json(body.model_dump())
    if previous.coins_at is not None and settings.coins == live:
        # Mismas monedas que las actuales: se conserva la cuenta (solo cambian botes o gemas)
        settings = replace(settings, coins=previous.coins, coins_at=previous.coins_at)
    else:
        # Monedas corregidas a mano (compras, regalos...): la cuenta empieza aquí
        settings = replace(settings, coins_at=horas.now())
    banca.save(settings)
    return _plan_json(settings, games)