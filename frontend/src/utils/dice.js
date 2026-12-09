// frontend/src/utils/dice.js

/** Caras de un dado, en orden (teclados, informes y matriz de la guía). */
export const FACES = [1, 2, 3, 4, 5, 6];

/** Por debajo de medio punto, una diferencia frente a la media no se resalta. */
export const NOTABLE = 0.005;

/** Por debajo de 0,05 puntos no se marca cambio de medidor ni diferencia entre opciones. */
export const MIN_DELTA = 0.0005;

const MID_GAIN = 0.025;
const HIGH_GAIN = 0.05;

export const DOUBLES_WARNING = {
    tercer_doble: '3er doble: pierdes turno y tu última ficha vuelve a casa.',
    bloqueo: 'Los dobles te obligan a romper tu bloqueo.',
    dobles: 'Los dobles te dejan peor que la media.',
};

const GROUP_TEXT = {
    cara: (g) => `algún ${g.valor}`,
    suma: (g) => `suma ${g.valor}`,
    dobles: () => 'dobles',
    tirada: (g) => `${g.dados[0][0]}-${g.dados[0][1]}`,
};

const describeDiceGroup = (group) => GROUP_TEXT[group.tipo]?.(group) ?? '';

/** Clase de intensidad para la matriz 6×6 de la guía de dados. */
export const toneClassOf = (gain) => {
    const abs = Math.abs(gain);
    if (abs < NOTABLE) return 'flat';
    const prefix = gain > 0 ? 'gain' : 'loss';
    if (abs >= HIGH_GAIN) return `${prefix}-high`;
    if (abs >= MID_GAIN) return `${prefix}-mid`;
    return `${prefix}-low`;
};

/** Clave de una tirada sin importar el orden: 5-4 y 4-5 son la misma. */
export const diceKey = (a, b) => `${Math.min(a, b)}-${Math.max(a, b)}`;

/**
 * 0.0312 -> "+3" (puntos de probabilidad de ganar, redondeados).
 * Con `digits` = 1 -> "+3.1": para cuando el redondeo a entero confundiría.
 */
export const points = (gain, digits = 0) => {
    const value = Number((gain * 100).toFixed(digits));
    return value > 0 ? `+${value}` : `${value}`;
};

/**
 * Umbral que manda el backend para cuando te queden `left` rotadas
 * (null si no queda ninguna). Los números viven solo en el backend.
 */
export const marginFor = (guide, left) => (guide && left > 0 ? guide.umbrales[left - 1] : null);

/** ¿Compensa rotar esta tirada con ese umbral? Sin umbral (sin rotadas) nunca. */
export const isRotate = (roll, margin) => margin != null && roll.diferencia <= -margin;

/** Lo que la guía dice de esos dados; null si no hay guía (turno del rival, sin modelo o sin rotadas que recomendar). */
export const findRoll = (guide, [a, b]) =>
    guide?.tiradas.find((r) => diceKey(...r.dados) === diceKey(a, b)) ?? null;

const pairWeight = ([a, b]) => (a === b ? 1 : 2);

/**
 * Deriva los datos de presentación de la regla táctica de rotación (`DiceGuide.jsx`).
 */
export const summarizeGuideRule = (guide, margin) => {
    const rotateRolls = guide.tiradas.filter((r) => isRotate(r, margin));
    const rotateChance = rotateRolls.reduce((acc, r) => acc + pairWeight(r.dados), 0);
    const rotatePct = Math.round((rotateChance / 36) * 100);
    const sameMargin = Math.abs(margin - guide.umbral) < 1e-6;
    const rule = sameMargin ? guide.regla : null;
    const items = rule
        ? rule.grupos.map(describeDiceGroup)
        : rotateRolls.map((r) => `${r.dados[0]}-${r.dados[1]}`);

    return {
        rotateCount: rotateRolls.length,
        keepCount: 21 - rotateRolls.length,
        rotatePct,
        action: rule?.accion ?? 'rotar',
        items,
    };
};