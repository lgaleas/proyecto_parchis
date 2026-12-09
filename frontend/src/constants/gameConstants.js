// frontend/src/constants/gameConstants.js

export const DICE_SIZE = 64;

export const COLORS = {
    bgWood: '#C9874A',
    bgBoard: '#7A4A24',
    stroke: '#000000',
    pathCell: '#FFFFFF',
    pathStroke: '#000000',
    safe: '#AAA49C',
    star: '#1F2937',
    red: '#E2553B',
    green: '#1FA34A',
    blue: '#1C86E3',
    yellow: '#E8B019',
    text: '#111111',
    highlight: '#FFD700',
    selected: '#42A5F5',
};

export const SAFE_CELLS = [1, 8, 13, 18, 25, 30, 35, 42, 47, 52, 59, 64];
export const MAIN_CELLS = 68;
export const META_STEP = 8;
export const HOME_ENTRY = { R: 64, Y: 30 };
/** Casilla de salida del nido de cada prefijo de ficha (la misma que usa el motor). */
export const EXIT_CELL = { R: 1, Y: 35 };

export const MY_SEAT = 'rojo';
export const RIVAL_SEAT = 'amarillo';
export const SEAT_PREFIX = { rojo: 'R', amarillo: 'Y' };

export const paletteFor = (iStart) => (iStart
    ? { mine: COLORS.red, rival: COLORS.yellow, topLeft: COLORS.blue, bottomRight: COLORS.green, mineName: 'ROJO', rivalName: 'AMARILLO' }
    : { mine: COLORS.yellow, rival: COLORS.red, topLeft: COLORS.green, bottomRight: COLORS.blue, mineName: 'AMARILLO', rivalName: 'ROJO' });

export const seatKey = (seat) => (seat === MY_SEAT ? 'mine' : 'rival');