// frontend/src/utils/moves.js
import { EXIT_CELL } from '../constants/gameConstants';
import { forwardPath } from './boardGeometry';

const MOVES = new Set(['MOVER', 'SACAR']);
const CAPTURES = new Set(['CAPTURA', 'CAPTURA_SALIDA']);

/** { R1: 10, Y2: 'home', ... } de un tablero { rojo: [...], amarillo: [...] }. */
const positionsOf = (board) => new Map(Object.values(board).flat().map((p) => [p.id, p.position]));

/**
 * Estela COMPLETA de un registro, sacada de los eventos y del tablero antes
 * y después: una por cada ficha que se movió, de su origen a donde acabó.
 * Así se ve también lo que el motor jugó solo (el 4 forzado tras elegir
 * el 2, un bono, el dado sobrante tras sacar ficha...).
 * Devuelve { segments: [{ficha, origen, camino, salida}], captures: [casilla] } o null.
 */
export const stepTrail = (before, after, events) => {
    if (!before || !after || !events?.length) return null;
    const from = positionsOf(before);
    const to = positionsOf(after);
    const movers = [];
    const victims = [];
    for (const event of events) {
        const [kind, id] = event.split(':');
        if (MOVES.has(kind) && !movers.includes(id)) movers.push(id);
        if (CAPTURES.has(kind)) victims.push(id);
    }

    const segments = movers.map((id) => {
        const left = from.get(id) === 'home';
        const origen = left ? EXIT_CELL[id[0]] : from.get(id);
        const end = to.get(id);
        if (origen == null || end == null || end === 'home') return null;
        const camino = origen === end ? [] : forwardPath(id, origen, end);
        return camino ? { ficha: id, origen, camino, salida: left } : null;
    }).filter(Boolean);

    const captures = victims.map((id) => from.get(id)).filter((cell) => typeof cell === 'number');
    return segments.length || captures.length ? { segments, captures } : null;
};