// Camino principal del tablero (recorrido completo)
export const MAIN_PATH = [
    { num: 65, x: 0, y: 10 },
    { num: 66, x: 1, y: 10 },
    { num: 67, x: 2, y: 10 },
    { num: 68, x: 3, y: 10 },
    { num: 1, x: 4, y: 10 },
    { num: 2, x: 5, y: 10 },
    { num: 3, x: 6, y: 10 },
    { num: 4, x: 7, y: 10 },

    { num: 5, x: 8, y: 11 },
    { num: 6, x: 8, y: 12 },
    { num: 7, x: 8, y: 13 },
    { num: 8, x: 8, y: 14 },
    { num: 9, x: 8, y: 15 },
    { num: 10, x: 8, y: 16 },
    { num: 11, x: 8, y: 17 },
    { num: 12, x: 8, y: 18 },

    { num: 13, x: 9, y: 18 },

    { num: 14, x: 10, y: 18 },
    { num: 15, x: 10, y: 17 },
    { num: 16, x: 10, y: 16 },
    { num: 17, x: 10, y: 15 },
    { num: 18, x: 10, y: 14 },
    { num: 19, x: 10, y: 13 },
    { num: 20, x: 10, y: 12 },
    { num: 21, x: 10, y: 11 },

    { num: 22, x: 11, y: 10 },
    { num: 23, x: 12, y: 10 },
    { num: 24, x: 13, y: 10 },
    { num: 25, x: 14, y: 10 },
    { num: 26, x: 15, y: 10 },
    { num: 27, x: 16, y: 10 },
    { num: 28, x: 17, y: 10 },
    { num: 29, x: 18, y: 10 },

    { num: 30, x: 18, y: 9 },

    { num: 31, x: 18, y: 8 },
    { num: 32, x: 17, y: 8 },
    { num: 33, x: 16, y: 8 },
    { num: 34, x: 15, y: 8 },
    { num: 35, x: 14, y: 8 },
    { num: 36, x: 13, y: 8 },
    { num: 37, x: 12, y: 8 },
    { num: 38, x: 11, y: 8 },

    { num: 39, x: 10, y: 7 },
    { num: 40, x: 10, y: 6 },
    { num: 41, x: 10, y: 5 },
    { num: 42, x: 10, y: 4 },
    { num: 43, x: 10, y: 3 },
    { num: 44, x: 10, y: 2 },
    { num: 45, x: 10, y: 1 },
    { num: 46, x: 10, y: 0 },

    { num: 47, x: 9, y: 0 },

    { num: 48, x: 8, y: 0 },
    { num: 49, x: 8, y: 1 },
    { num: 50, x: 8, y: 2 },
    { num: 51, x: 8, y: 3 },
    { num: 52, x: 8, y: 4 },
    { num: 53, x: 8, y: 5 },
    { num: 54, x: 8, y: 6 },
    { num: 55, x: 8, y: 7 },

    { num: 56, x: 7, y: 8 },
    { num: 57, x: 6, y: 8 },
    { num: 58, x: 5, y: 8 },
    { num: 59, x: 4, y: 8 },
    { num: 60, x: 3, y: 8 },
    { num: 61, x: 2, y: 8 },
    { num: 62, x: 1, y: 8 },
    { num: 63, x: 0, y: 8 },

    { num: 64, x: 0, y: 9 },
];

// Caminos finales (home run) para cada jugador
export const RED_HOME_RUN = [
    { id: 'R1', x: 1, y: 9 },
    { id: 'R2', x: 2, y: 9 },
    { id: 'R3', x: 3, y: 9 },
    { id: 'R4', x: 4, y: 9 },
    { id: 'R5', x: 5, y: 9 },
    { id: 'R6', x: 6, y: 9 },
    { id: 'R7', x: 7, y: 9 },
    { id: 'R8', x: 8, y: 9 }, // Triángulo rojo (Meta)
];

export const GREEN_HOME_RUN = [
    { id: 'G1', x: 9, y: 17 },
    { id: 'G2', x: 9, y: 16 },
    { id: 'G3', x: 9, y: 15 },
    { id: 'G4', x: 9, y: 14 },
    { id: 'G5', x: 9, y: 13 },
    { id: 'G6', x: 9, y: 12 },
    { id: 'G7', x: 9, y: 11 },
    { id: 'G8', x: 9, y: 10 }, // Triángulo verde (Meta)
];

export const YELLOW_HOME_RUN = [
    { id: 'Y1', x: 17, y: 9 },
    { id: 'Y2', x: 16, y: 9 },
    { id: 'Y3', x: 15, y: 9 },
    { id: 'Y4', x: 14, y: 9 },
    { id: 'Y5', x: 13, y: 9 },
    { id: 'Y6', x: 12, y: 9 },
    { id: 'Y7', x: 11, y: 9 },
    { id: 'Y8', x: 10, y: 9 }, // Triángulo amarillo (Meta)
];

export const BLUE_HOME_RUN = [
    { id: 'B1', x: 9, y: 1 },
    { id: 'B2', x: 9, y: 2 },
    { id: 'B3', x: 9, y: 3 },
    { id: 'B4', x: 9, y: 4 },
    { id: 'B5', x: 9, y: 5 },
    { id: 'B6', x: 9, y: 6 },
    { id: 'B7', x: 9, y: 7 },
    { id: 'B8', x: 9, y: 8 }, // Triángulo azul (Meta)
];
