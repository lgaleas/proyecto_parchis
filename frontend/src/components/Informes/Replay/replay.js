// frontend/src/components/Informes/Replay/replay.js
/** Lógica pura de la repetición: marcas, saltos por turno, serie del medidor y dados de cada asiento. */
import { MY_SEAT, RIVAL_SEAT } from '../../../constants/gameConstants';

export const BASE_MS = 1200;
export const SPEEDS = [0.5, 1, 2, 4];

// Evento del motor -> marca en la línea de tiempo, por prioridad (una captura tapa a una meta)
const MARK_EVENTS = [
    ['CAPTURA', 'capture'],
    ['CAPTURA_SALIDA', 'capture'],
    ['META', 'meta'],
    ['TRIPLE_DOBLE', 'punish'],
];

export const MARKS = {
    capture: { icon: 'swords', label: 'Captura' },
    meta: { icon: 'star', label: 'Meta' },
    punish: { icon: 'alert', label: '3er doble' },
};

export const markOf = (step) => {
    const kinds = new Set(step.eventos.map((event) => event.split(':')[0]));
    return MARK_EVENTS.find(([kind]) => kinds.has(kind))?.[1] ?? null;
};

/** Un turno empieza con unos dados (o un ajuste manual del tablero). */
const isTurnStart = (step) => step.tipo !== 'jugada';

export const nextTurn = (steps, index) => {
    for (let k = index + 1; k <= steps.length; k += 1) {
        if (isTurnStart(steps[k - 1])) return k;
    }
    return steps.length;
};

export const prevTurn = (steps, index) => {
    for (let k = index - 1; k >= 1; k -= 1) {
        if (isTurnStart(steps[k - 1])) return k;
    }
    return 0;
};

/** Tu P(ganar) en cada índice (0 = inicio): los pasos sin medidor arrastran el último valor. */
export const meterSeries = (steps) => {
    const first = steps.find((s) => s.probabilidadGanar != null)?.probabilidadGanar ?? 0.5;
    const series = [first];
    let current = first;
    for (const step of steps) {
        if (step.probabilidadGanar != null) current = step.probabilidadGanar;
        series.push(current);
    }
    return series;
};

/** Últimos dados de cada asiento tras los primeros `count` registros (null si aún no tiró). */
export const lastRolls = (steps, count) => {
    const rolls = { [MY_SEAT]: null, [RIVAL_SEAT]: null };
    for (const step of steps.slice(0, count)) {
        if (step.tipo === 'tirada') rolls[step.jugador] = { dados: step.dados };
    }
    return rolls;
};