// frontend/src/utils/reportText.js
/**
 * El reporte de estadísticas como texto plano, para pegarlo donde haga
 * falta. Sale del mismo JSON que dibuja la UI (ver api/client.StatsReport)
 * y usa los mismos formatos de informes.js: aquí no se recalcula nada.
 * Texto plano sin emojis: las alertas se marcan con «[!]».
 */

import {
    EVENTS, LEVELS, RESULTS, bandLabel, errPts, fixed, formatMetric, hour, laneLabel, metricLabel,
    money, pct, pts, range, signedZ, stakeLabel, when,
} from './informes';

const ALERT_MARK = ' [!]';

const line = (label, value) => `  ${label}: ${value}`;
const flag = (alert) => (alert ? ALERT_MARK : '');
const margin = (value, digits = 1) => (value == null ? '' : ` ± ${(value * 100).toFixed(digits)}`);

const header = (data, incomplete) => [
    'REPORTE DE ESTADÍSTICAS · Parchís IA',
    line('Generado', new Date().toLocaleString('es-EC')),
    line('Partidas', incomplete ? 'ganadas, perdidas e incompletas' : 'ganadas y perdidas'),
    line('Medidas con la IA', `${data.medicion.medidas} de ${data.medicion.total}`),
    line('Leyenda', '[!] = se sale de lo esperable con dados justos'),
];

const summary = ({ resumen: r }) => [
    'RESUMEN',
    line('Partidas', `${r.partidas} (${r.ganadas} ganadas · ${r.perdidas} perdidas · ${r.incompletas} incompletas)`),
    line('Victorias', r.victorias == null ? '—' : `${pct(r.victorias)} (al 95%: ${range(r.intervalo)})`),
    line('Esperadas por el juego', range(r.esperadas)),
    line('Ventaja de juego', `${pts(r.ventaja)} pts por partida (regalos del rival ${pts(r.regalosRival)})`),
    line('Suerte neta', `${pts(r.suerteNeta)} pts${margin(r.suerteMargen)}`),
    line('Por partida', `${fixed(r.tiradasPorPartida, 0)} tiradas · ${fixed(r.minutosPorPartida, 0)} min`),
    line('Capturas por partida', `comes ${fixed(r.comesPorPartida)} · te comen ${fixed(r.teComenPorPartida)}`),
    line('Remontadas · derrumbes', `${r.remontadas ?? '—'} · ${r.derrumbes ?? '—'}`),
    line('Siguiendo a la IA', `${pct(r.siguiendoIA, 0)} · ${r.rotadas} rotadas con gemas`),
];

const wonVsLost = ({ ganadasVsPerdidas: rows }) => {
    if (!rows.length) return [];
    return [
        '',
        'GANADAS VS PERDIDAS (media por partida)',
        ...rows.map((row) => `  ${metricLabel(row.metrica)}: ganadas ${formatMetric(row.metrica, row.ganadas)}`
            + ` · perdidas ${formatMetric(row.metrica, row.perdidas)}`),
    ];
};

const diceSide = (name, side) => {
    if (!side.tiradas) return [];
    const byHome = ['conFichasEnCasa', 'sinFichasEnCasa'].flatMap((key) => {
        const group = side[key];
        if (!group.tiradas) return [];
        const events = group.eventos.map((e) => `${EVENTS[e.evento]} ${pct(e.porcentaje)} (z ${signedZ(e.z)})${flag(e.alerta)}`);
        return [`    ${key === 'conFichasEnCasa' ? 'Con' : 'Sin'} fichas en casa · ${group.tiradas} tiradas: ${events.join(' · ')}`];
    });
    return [
        `  ${name} · ${side.tiradas} tiradas`,
        `    Media de la suma: ${fixed(side.media, 2)} (z ${signedZ(side.zMedia)})${flag(side.alertaMedia)}`,
        ...side.eventos.map((e) => `    ${EVENTS[e.evento]}: ${pct(e.porcentaje)} (esperado ${pct(e.esperado)}, z ${signedZ(e.z)})${flag(e.alerta)}`),
        `    Chi² de las caras: ${side.chi2.toFixed(1)}${flag(side.alertaChi2)}`,
        `    Caras: ${side.caras.map((c) => `${c.cara}=${c.cuenta} (${pct(c.porcentaje)})`).join(' · ')}`,
        ...byHome,
    ];
};

const dice = ({ dados }) => {
    if (!dados.ambos.tiradas) return ['', 'DADOS', '  Sin datos.'];
    const { justo } = dados;
    return [
        '',
        'DADOS',
        line('Dados justos', `media ${justo.media.toFixed(2)} · algún 5 ${pct(justo.algun5)} · dobles ${pct(justo.dobles)} · chi² < ${justo.limiteChi2.toFixed(1)}`),
        ...(dados.rotadasExcluidas > 0 ? [line('Aviso', `sin tus ${dados.rotadasExcluidas} tiradas rotadas con gemas (no son azar)`)] : []),
        ...diceSide('Tú', dados.tu),
        ...diceSide('Rivales', dados.rivales),
    ];
};

const EXPOSURE_VERDICT = {
    mas: 'ALERTA: el rival acierta más de lo que permiten unos dados justos (rota con gemas o los dados no son justos).',
    menos: 'El rival come menos de lo que podría.',
};

const exposure = ({ exposicion: e }) => {
    if (!e) return [];
    return [
        '',
        'FICHAS EXPUESTAS (¿te comen más de lo que predice la IA?)',
        line('Expuestas', e.exposiciones),
        line('Te comieron', `${e.comidas} · la IA esperaba ${e.esperadas.toFixed(1)} (z ${signedZ(e.z)})`),
        line('Imprevistas', e.imprevistas),
        ...e.tramos.map((t) => `  Riesgo ${pct(t.desde, 0)}–${pct(t.hasta, 0)}: ${t.exposiciones} exposiciones · previsto ${pct(t.previsto)}`
            + ` · real ${pct(t.real)} (al 95%: ${range([t.bajo, t.alto])})`),
        ...e.porBote.map((b) => `  Bote ${stakeLabel(b.bote)}: ${b.exposiciones} exposiciones · te comieron ${b.comidas}`
            + ` · esperadas ${b.esperadas.toFixed(1)} (z ${signedZ(b.z)})${flag(b.alerta === 'mas')}`),
        line('Veredicto', EXPOSURE_VERDICT[e.alerta] ?? 'Te comen lo que cabe esperar con dados justos.'),
    ];
};

const luck = ({ suerte: s }) => {
    if (!s) return ['', 'SUERTE', '  Sin medir.'];
    const sides = [['tu', 'Tú'], ['rivales', 'Rivales']].map(([key, name]) => {
        const side = s.porLado[key];
        return `  ${name}: total ${pts(side.total)} · por partida ${pts(side.porPartida)}${margin(side.margen)}${flag(side.alerta)}`
            + ` · sin dobles ni gemas ${pts(side.pura)}${margin(side.puraMargen)}${flag(side.puraAlerta)}`;
    });
    const byStake = s.rivalPorBote.length
        ? [
            '  Suerte del rival por bote (sin el efecto de los dobles):',
            ...s.rivalPorBote.map((b) => `    ${stakeLabel(b.bote)}: ${pts(b.pura)}${margin(b.margen)} (${b.partidas} partidas)${flag(b.alerta)}`),
        ]
        : [];
    return [
        '',
        `SUERTE (${s.partidas} partidas medidas, en puntos)`,
        ...sides,
        ...s.porResultado.map((row) => `  Neta en las ${RESULTS[row.resultado].label.toLowerCase()}s: ${pts(row.media)}${margin(row.margen)} (${row.partidas} partidas)`),
        line('Ganadas con la suerte en contra', `${s.ganadasConSuerteEnContra} de ${s.ganadas}`),
        line('Perdidas con la suerte a favor', `${s.perdidasConSuerteAFavor} de ${s.perdidas}`),
        '  Suerte por tramo (tu P(ganar) antes de tirar):',
        ...s.porTramo.map((b) => `    ${bandLabel(b)}: tú ${pts(b.tu.media, 2)}${margin(b.tu.margen, 2)} (${b.tu.tiradas})${flag(b.tu.alerta)}`
            + ` · rivales ${pts(b.rivales.media, 2)}${margin(b.rivales.margen, 2)} (${b.rivales.tiradas})${flag(b.rivales.alerta)}`),
        ...byStake,
    ];
};

const level = ({ nivel: n }) => {
    if (!n) return [];
    return [
        '',
        'NIVEL DE JUEGO (error medio por decisión, en puntos; 0 = perfecto)',
        line('Tú', errPts(n.mio)),
        line('Rivales', `media ${errPts(n.rivalMedia)} · mediana ${errPts(n.rivalMediana)} · mejor ${errPts(n.rivalMejor)} · peor ${errPts(n.rivalPeor)}`),
        ...n.porTercio.map((t) => `  Rivales ${LEVELS[t.grupo].toLowerCase()}: error ${errPts(t.error)} · ganadas ${t.ganadas}/${t.partidas} · ventaja ${pts(t.ventaja)}`),
    ];
};

const coherence = ({ coherencia: c }, started) => {
    if (!c) return [];
    return [
        '',
        'COHERENCIA DE LA RED ANTES DE TIRAR',
        ...c.grupos.map((g) => `  ${laneLabel(g.grupo)}: ${g.tiradas} tiradas · error ${g.error == null ? '—' : (g.error * 100).toFixed(1)} · sesgo ${pts(g.sesgo)}`),
        '  Las más incoherentes:',
        ...c.peores.map((p) => `    ${started.has(p.partida) ? when(started.get(p.partida)) : '—'} ${hour(p.hora)} · pasillo ${p.pasillo} · ${pts(p.desfase)}`),
    ];
};

const stakes = ({ botes, partidasPorBote }) => {
    if (!botes.length) return [];
    return [
        '',
        `BOTES (mínimo ${partidasPorBote} partidas por bote)`,
        ...botes.map((b) => `  ${stakeLabel(b.bote)}: ${b.ganadas}/${b.partidas} ganadas · real ${pct(b.victorias, 0)} (${range(b.intervalo)})`
            + ` · esperadas ${range(b.esperadas)} · ventaja ${pts(b.ventaja)} · balance ${money(b.balance)}`
            + ` · por partida ${money(b.balancePorPartida)} · faltan ${b.faltan || 0}`),
    ];
};

const games = ({ partidas }) => [
    '',
    `PARTIDAS (${partidas.length}, de la más nueva a la más antigua)`,
    ...[...partidas].reverse().map((g) => `  ${when(g.inicio)} · ${RESULTS[g.resultado].label}`
        + ` · bote ${g.bote == null ? '—' : stakeLabel(g.bote)}`
        + ` · tiradas ${g.tiradasMias}/${g.tiradasRival} · ${g.minutos} min · come ${g.comes}-${g.teComen}`
        + ` · suerte ${pts(g.suerteNeta)} · juego ${pts(g.ventaja)}`
        + ` · err ${errPts(g.errorMio)} / rival ${errPts(g.errorRival)}`),
];

const keyRolls = ({ tiradasClave }, started) => {
    if (!tiradasClave.length) return [];
    return [
        '',
        'TIRADAS QUE MÁS MOVIERON LA PARTIDA (suerte para quien tiró, en puntos)',
        ...tiradasClave.map((t) => `  ${started.has(t.partida) ? when(started.get(t.partida)) : '—'} ${hour(t.hora)}`
            + ` · ${t.mia ? 'tú' : 'rival'} ${t.dados[0]}-${t.dados[1]} · ${pts(t.suerte)}`),
    ];
};

/** Todo el reporte de estadísticas como un único texto plano. */
export const buildReport = (data, incomplete) => {
    const started = new Map(data.partidas.map((g) => [g.id, g.inicio]));
    return [
        ...header(data, incomplete),
        '',
        ...summary(data),
        ...wonVsLost(data),
        ...dice(data),
        ...exposure(data),
        ...luck(data),
        ...level(data),
        ...coherence(data, started),
        ...stakes(data),
        ...games(data),
        ...keyRolls(data, started),
    ].join('\n');
};