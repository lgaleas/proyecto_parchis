// frontend/src/utils/informes.js
import { points } from './dice';
import { formatAmount, parseAmount, percent } from './texts';

export const RESULTS = {
    ganadas: { label: 'Ganada', tone: 'won', chip: 'success' },
    perdidas: { label: 'Perdida', tone: 'lost', chip: 'danger' },
    incompletas: { label: 'Incompleta', tone: 'open', chip: '' },
};

export const RESULT_LEGEND = [
    { label: 'Ganadas', tone: 'won' },
    { label: 'Perdidas', tone: 'lost' },
    { label: 'Incompletas', tone: 'open' },
];

export const SIDES = [
    ['tu', 'Tú', 'mine'],
    ['rivales', 'Rivales', 'rival'],
];

export const EVENTS = { algun5: 'Algún 5', dobles: 'Dobles', paraSalir: 'Para salir (algún 5 o suma 5)' };
export const LEVELS = { fuertes: 'Fuertes', medios: 'Medios', flojos: 'Flojos' };

export const MEASURE = {
    NONE: 'sin-modelo',
    STALE: 'desactualizado',
    RUNNING: 'midiendo',
    OK: 'al-dia',
};

export const pct = (v, digits = 1) => (v == null ? '—' : percent(v, digits));
export const pctAxis = (v) => percent(v, 0);
export const pts = (v, digits = 1) => (v == null ? '—' : points(v, digits));
export const errPts = (v) => (v == null ? '—' : (v * 100).toFixed(2));
export const signedZ = (z) => `${z >= 0 ? '+' : ''}${z.toFixed(1)}`;
export const fixed = (v, digits = 1) => (v == null ? '—' : v.toFixed(digits));
export const coins = (v) => (v == null ? '—' : formatAmount(v));
export const money = (v) => (v == null ? '—' : `${v < 0 ? '−' : '+'}${formatAmount(Math.round(Math.abs(v)))}`);
export const stakeLabel = (bote) => (bote == null ? 'Todos' : formatAmount(bote));
export const when = (iso) => (iso ? iso.slice(0, 16).replace('T', ' ') : '—');
export const hour = (iso) => (iso ? iso.slice(11, 16) : '—');
export const range = (pair, format = pct) => (pair ? `${format(pair[0], 0)}–${format(pair[1], 0)}` : '—');
export const laneLabel = (group) => (group === 'todas' ? 'Todas' : `Pasillo ${group}`);

export const toneOf = (v) => {
    if (v == null || v === 0) return '';
    return v > 0 ? 'good' : 'bad';
};

export const modelHint = (measure, what) => {
    if (measure === MEASURE.RUNNING) return 'Midiendo con la IA… aparecerá aquí en cuanto termine.';
    if (measure === MEASURE.STALE) return `Aún no se midió ${what} con la IA: pulsa «Actualizar» arriba.`;
    if (measure === MEASURE.NONE) return `Hace falta el modelo para medir ${what}.`;
    return 'Aún no hay datos suficientes.';
};

/**
 * Una frase que responde «¿ganas por suerte o por juego?» con la suerte neta
 * y la ventaja de juego por partida. [tono del aviso, texto]; null sin medir.
 * La suerte cuenta como justa si cabe en su margen al 95 %.
 */
export const whyVerdict = (r) => {
    if (r.ventaja == null || r.suerteNeta == null) return null;
    const fairDice = Math.abs(r.suerteNeta) <= (r.suerteMargen ?? 0);
    if (r.ventaja >= 0) {
        if (fairDice) return ['success', 'Ganas por cómo juegas: los dados han sido justos.'];
        return r.suerteNeta < 0
            ? ['success', 'Juegas mejor que tus rivales aunque los dados van en tu contra.']
            : ['success', 'Juegas mejor que tus rivales y además los dados te ayudan.'];
    }
    if (!fairDice && r.suerteNeta > 0) return ['danger', 'Los dados te ayudan, pero regalas más puntos que tus rivales.'];
    return ['danger', 'Regalas más puntos jugando que tus rivales.'];
};

export const bandLabel = ({ desde, hasta }) => {
    if (desde <= 0) return `Perdiendo (<${percent(hasta, 0)})`;
    if (hasta >= 1) return `Ganando (>${percent(desde, 0)})`;
    return `Pareja (${percent(desde, 0)}–${percent(hasta, 0)})`;
};

export const around0 = (values, minimum = 0.01) => {
    const bound = Math.max(minimum, ...values.filter(Number.isFinite).map(Math.abs));
    return [-bound, bound];
};

const oneDecimal = (v) => v.toFixed(1);
const noDecimals = (v) => v.toFixed(0);
const twoDecimals = (v) => v.toFixed(2);
const signedPoints = (v) => pts(v);

const METRICS = {
    comes: ['Fichas que comes', oneDecimal],
    teComen: ['Fichas que te comen', oneDecimal],
    tiradas: ['Tiradas', noDecimals],
    dadosMios: ['Media de tus dados', twoDecimals],
    dadosRival: ['Media de los del rival', twoDecimals],
    suerteNeta: ['Suerte neta (pts)', signedPoints],
    ventaja: ['Ventaja de juego (pts)', signedPoints],
    suerteMasVentaja: ['Suerte + ventaja (pts)', signedPoints],
    errorMio: ['Tu error por decisión (pts)', errPts],
    errorRival: ['Error del rival por decisión (pts)', errPts],
};

export const metricLabel = (key) => METRICS[key]?.[0] ?? key;
export const formatMetric = (key, v) => (v == null ? '—' : (METRICS[key]?.[1] ?? String)(v));

const shortStake = (n) => (parseAmount(formatAmount(n)) === n ? formatAmount(n) : String(n));

export const toBankrollForm = (settings) => ({
    coins: String(settings.monedas),
    stakes: settings.botes.map(shortStake).join(' '),
    noGems: settings.gemas === false,
});

export const parseBankrollForm = (form) => {
    const coinsValue = parseAmount(form.coins);
    const stakes = form.stakes.trim().split(/[\s;]+/).filter(Boolean).map(parseAmount);
    return {
        errors: {
            coins: coinsValue === null || coinsValue < 0,
            stakes: !stakes.length || stakes.some((s) => !(s > 0)),
        },
        body: { monedas: coinsValue, botes: stakes, gemas: !form.noGems },
    };
};