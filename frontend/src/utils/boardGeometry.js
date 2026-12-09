// frontend/src/utils/boardGeometry.js
import { HOME_ENTRY, MAIN_CELLS, META_STEP } from '../constants/gameConstants';
import {
    BLUE_HOME_RUN,
    GREEN_HOME_RUN,
    MAIN_PATH,
    RED_HOME_RUN,
    YELLOW_HOME_RUN,
} from '../constants/boardPaths';

/*
 * Geometría del tablero en múltiplos estrictos de 4px (rejilla lógica 19×19):
 * - Todas las casillas tienen su centro geométrico exacto en (r.x + r.w / 2, r.y + r.h / 2).
 * - Por ese centro exacto pasan siempre las guías amarillas y se ubican las estrellas
 *   de casillas seguras y las fichas solitarias.
 * - Cuando varias fichas comparten casilla, se reparten simétricamente alrededor del
 *   centro con un radio único (SHARED_RADIUS), dejando libres los 16px de cada
 *   extremo (2 fichas) o 4px (3-4 fichas) para el número de casilla y el corte del cruce.
 */
export const FRAME = 16;
const LANE = 32;
const SPAN = 80;
const NEAR_CELLS = 7;
const NEAR = NEAR_CELLS * LANE; // 224
const CROSS = 3 * SPAN; // 240
export const BOARD_SIZE = 2 * FRAME + 2 * NEAR + CROSS; // 720

const IN = FRAME + NEAR; // 240
const OUT = IN + CROSS; // 480
const MID = IN + CROSS / 2; // 360

const NUMBER_GAP = 16;
const EDGE = 4;
const MAX_RADIUS = 12;
const SHARED_RADIUS = 8; // 2 a 4 fichas en la misma casilla
const META_SHIFT = 16;
const META_RADIUS = 12;
const META_BOX = 64;
const META_REACH = (CROSS / 2 - LANE) / 2; // 44

const NEST_INSET = 8;
const NEST_SIZE = NEAR - 2 * NEST_INSET; // 208
export const NEST_PAD = 24;
export const NEST_HOLE = 24;
const NEST_PIECE_RADIUS = 16;

export const INNER_RECT = { x: IN + LANE, y: IN + LANE, w: CROSS - 2 * LANE, h: CROSS - 2 * LANE };

const offset = (i) => {
    if (i < NEAR_CELLS) return FRAME + i * LANE;
    if (i === NEAR_CELLS) return IN;
    if (i <= 10) return IN + (i - 8) * SPAN;
    if (i === 11) return OUT - LANE;
    return OUT + (i - 12) * LANE;
};

const size = (i) => (i >= 8 && i <= 10 ? SPAN : LANE);

const gridRect = (cell) => ({ x: offset(cell.x), y: offset(cell.y), w: size(cell.x), h: size(cell.y) });

export const isMetaCell = (id) => Number(String(id).slice(1)) === META_STEP;

const metaRect = (grid) => {
    const dx = Math.sign(grid.x + grid.w / 2 - MID);
    const dy = Math.sign(grid.y + grid.h / 2 - MID);
    const cx = MID + dx * META_REACH;
    const cy = MID + dy * META_REACH;
    return { x: cx - META_BOX / 2, y: cy - META_BOX / 2, w: META_BOX, h: META_BOX };
};

const CORNERS = [
    [{ x: IN, y: IN }, { x: IN + LANE, y: IN + LANE }],
    [{ x: OUT, y: IN }, { x: OUT - LANE, y: IN + LANE }],
    [{ x: OUT, y: OUT }, { x: OUT - LANE, y: OUT - LANE }],
    [{ x: IN, y: OUT }, { x: IN + LANE, y: OUT - LANE }],
].map(([outer, inner]) => ({
    outer,
    inner,
    center: { x: (outer.x + inner.x) / 2, y: (outer.y + inner.y) / 2 },
    x0: Math.min(outer.x, inner.x),
    y0: Math.min(outer.y, inner.y),
}));

const vertices = (r) => [
    { x: r.x, y: r.y },
    { x: r.x + r.w, y: r.y },
    { x: r.x + r.w, y: r.y + r.h },
    { x: r.x, y: r.y + r.h },
];
const contains = (r, p) => p.x > r.x && p.x < r.x + r.w && p.y > r.y && p.y < r.y + r.h;
const same = (a, b) => a.x === b.x && a.y === b.y;

const cornerPoints = (r) => {
    const corner = CORNERS.find((c) => contains(r, c.center));
    if (!corner) return null;
    const { outer, inner, x0, y0 } = corner;
    const inSquare = (p) => p.x >= x0 && p.x <= x0 + LANE && p.y >= y0 && p.y <= y0 + LANE;
    const cut = vertices(r).find((p) => inSquare(p) && !same(p, outer));
    return vertices(r).map((p) => (same(p, cut) ? inner : p));
};

const RECTS = new Map([
    ...MAIN_PATH.map((cell) => [cell.num, gridRect(cell)]),
    ...[...RED_HOME_RUN, ...GREEN_HOME_RUN, ...YELLOW_HOME_RUN, ...BLUE_HOME_RUN].map((cell) => [
        cell.id,
        isMetaCell(cell.id) ? metaRect(gridRect(cell)) : gridRect(cell),
    ]),
]);

const POLYGONS = new Map(
    [...RECTS].map(([position, r]) => [
        position,
        (cornerPoints(r) ?? vertices(r)).map((p) => `${p.x},${p.y}`).join(' '),
    ]),
);

const cellRect = (position) => RECTS.get(position) ?? null;

export const cellPolygon = (position) => POLYGONS.get(position) ?? null;

/** Centro geométrico exacto de cada casilla (para estrellas, fichas solitarias y línea guía). */
export const cellCenter = (position) => {
    const r = cellRect(position);
    return r ? { x: r.x + r.w / 2, y: r.y + r.h / 2 } : null;
};

const numberAtEnd = (r) => {
    const wide = r.w > r.h;
    const middle = wide ? r.x + r.w / 2 : r.y + r.h / 2;
    return middle < MID;
};

/** Posición del número en la franja interior de 16px mirando al pasillo de su brazo. */
export const numberPoint = (num) => {
    const r = cellRect(num);
    const atEnd = numberAtEnd(r);
    const half = NUMBER_GAP / 2;
    return r.w > r.h
        ? { x: atEnd ? r.x + r.w - half : r.x + half, y: r.y + r.h / 2 }
        : { x: r.x + r.w / 2, y: atEnd ? r.y + r.h - half : r.y + half };
};

/**
 * Ubicación de la ficha `index` de `count` dentro de una casilla:
 * - Si está sola (`count === 1`), busca SIEMPRE el centro exacto de la casilla.
 * - Si hay varias (`count >= 2`), se reparten simétricamente respecto al centro.
 */
export const pieceSlot = (position, index = 0, count = 1) => {
    const r = cellRect(position);
    if (!r) return null;

    const cx = r.x + r.w / 2;
    const cy = r.y + r.h / 2;

    if (r.w === r.h) {
        if (count <= 1) return { x: cx, y: cy, radius: META_RADIUS, hit: { ...r } };
        if (count === 2) {
            const dx = (index === 0 ? -1 : 1) * META_SHIFT;
            return {
                x: cx + dx,
                y: cy,
                radius: META_RADIUS,
                hit: { x: cx + (index === 0 ? -2 * META_SHIFT : 0), y: r.y, w: 2 * META_SHIFT, h: r.h },
            };
        }
        const x = cx + (index % 2 ? 1 : -1) * META_SHIFT;
        const y = cy + (index < 2 ? -1 : 1) * META_SHIFT;
        return {
            x,
            y,
            radius: META_RADIUS,
            hit: { x: x - META_SHIFT, y: y - META_SHIFT, w: 2 * META_SHIFT, h: 2 * META_SHIFT },
        };
    }

    if (count <= 1) {
        return { x: cx, y: cy, radius: MAX_RADIUS, hit: { ...r } };
    }

    const wide = r.w > r.h;
    const span = count === 2 ? SPAN - 2 * NUMBER_GAP : SPAN - 2 * EDGE; // 48px para 2 fichas, 72px para 3-4
    const step = span / count;
    const start = (wide ? r.x : r.y) + (SPAN - span) / 2 + step * index;
    const along = start + step / 2;

    return wide
        ? {
            x: along,
            y: cy,
            radius: SHARED_RADIUS,
            hit: { x: start, y: r.y, w: step, h: r.h },
        }
        : {
            x: cx,
            y: along,
            radius: SHARED_RADIUS,
            hit: { x: r.x, y: start, w: r.w, h: step },
        };
};

const nestAt = (col, row) => ({
    x: FRAME + NEST_INSET + col * (NEAR + CROSS),
    y: FRAME + NEST_INSET + row * (NEAR + CROSS),
    size: NEST_SIZE,
});

export const NESTS = {
    topLeft: nestAt(0, 0),
    rival: nestAt(1, 0),
    mine: nestAt(0, 1),
    bottomRight: nestAt(1, 1),
};

const SPOT = [0.25, 0.75].map((f) => NEST_PAD + (NEST_SIZE - 2 * NEST_PAD) * f);
export const NEST_SPOTS = [[0, 0], [1, 0], [0, 1], [1, 1]].map(([i, j]) => ({ x: SPOT[i], y: SPOT[j] }));

export const nestSlot = (nest, homeSlot) => {
    const spot = NEST_SPOTS[homeSlot];
    if (!spot) return null;
    const x = nest.x + spot.x;
    const y = nest.y + spot.y;
    return {
        x,
        y,
        radius: NEST_PIECE_RADIUS,
        hit: { x: x - NEST_HOLE, y: y - NEST_HOLE, w: 2 * NEST_HOLE, h: 2 * NEST_HOLE },
    };
};

/**
 * Calcula los huecos (`slotOf`) y las coordenadas exactas (`pieceSpots`)
 * de todas las fichas sobre el tablero para mantener `GameBoard` libre de cálculos.
 */
export const layoutBoardPieces = (myPieces, rivalPieces) => {
    const all = [...myPieces, ...rivalPieces];
    const count = new Map();
    const index = new Map();
    for (const p of all) {
        if (p.position === 'home') continue;
        const n = count.get(p.position) ?? 0;
        index.set(p.id, n);
        count.set(p.position, n + 1);
    }
    const slotOf = (piece) => (piece.position !== 'home'
        ? { slotIndex: index.get(piece.id), slotCount: count.get(piece.position) }
        : { slotIndex: 0, slotCount: 1 });

    const pieceSpots = new Map();
    const register = (pieces, nest) => {
        for (const p of pieces) {
            const { slotIndex, slotCount } = slotOf(p);
            const spot = p.position === 'home'
                ? nestSlot(nest, p.homeSlot)
                : pieceSlot(p.position, slotIndex, slotCount);
            if (spot) pieceSpots.set(p.id, { ...spot, position: p.position, slotCount });
        }
    };
    register(myPieces, NESTS.mine);
    register(rivalPieces, NESTS.rival);
    return { slotOf, pieceSpots };
};

const nextCell = (prefix, position) => {
    if (typeof position === 'number') {
        if (position === HOME_ENTRY[prefix]) return `${prefix}1`;
        return position === MAIN_CELLS ? 1 : position + 1;
    }
    const step = Number(position.slice(1));
    return step < META_STEP ? `${prefix}${step + 1}` : null;
};

export const forwardPath = (pieceId, from, to) => {
    if (from === 'home' || to === 'home') return null;
    const prefix = pieceId[0];
    const path = [];
    let position = from;
    for (;;) {
        position = nextCell(prefix, position);
        if (position === null) return null;
        path.push(position);
        if (position === to) return path;
    }
};