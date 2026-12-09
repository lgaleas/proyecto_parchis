// frontend/src/components/Entrenamiento/constants.js

// estado -> [tono, texto, icono]
export const STATE = {
    inactivo: ['', 'Sin entrenamientos', 'info'],
    iniciando: ['info', 'Iniciando', 'loader'],
    entrenando: ['info', 'Entrenando', 'brain'],
    evaluando: ['warning', 'Evaluando', 'scale'],
    terminado: ['success', 'Terminado', 'check-circle'],
    detenido: ['warning', 'Detenido', 'stop'],
    interrumpido: ['danger', 'Interrumpido', 'alert'],
    error: ['danger', 'Error', 'alert'],
};

// fase -> [icono, texto]
export const PHASES = {
    autojuego: ['dice', 'Autojuego'],
    evaluacion: ['scale', 'Evaluación'],
    prueba_final: ['flag', 'Prueba final'],
    publicando: ['save', 'Publicando'],
};

// pestañas: [clave, texto, icono]
export const TABS = [
    ['corrida', 'Corrida', 'chart'],
    ['nueva', 'Nueva corrida', 'sliders'],
    ['modelos', 'Modelos', 'database'],
    ['sistema', 'Sistema', 'cpu'],
];

// tipo de modelo (backend) -> [chip, texto]
export const KINDS = {
    en_uso: ['success', 'en uso en la web'],
    candidato: ['brand', 'candidato'],
    respaldo: ['', 'respaldo'],
    trabajo: ['info', 'copia de trabajo'],
    otro: ['warning', 'sin ordenar'],
};

export const DEPTHS = [
    [0, 'Profundidad 0', 'Solo la red valora cómo queda la tirada. Es la más rápida.'],
    [1, 'Profundidad 1', 'Promedia las 36 tiradas siguientes. Unas 25 veces más lenta que la 0.'],
    [2, 'Profundidad 2', 'Búsqueda selectiva a dos tiradas, como en la web. Muy lenta: usa pocas partidas de evaluación.'],
];

export const DEVICES = [
    ['cpu', 'CPU'],
    ['auto', 'Automático (GPU si la hay)'],
    ['cuda', 'GPU (CUDA)'],
];

export const PRESETS = [
    ['Prueba rápida', 'Comprueba que todo funciona (minutos)', {
        partidas: '5000', evaluarCada: '2500', partidasEval: '200', informe: '1000', paciencia: '0',
    }],
    ['Estándar', '100.000 partidas, 4 evaluaciones', {
        partidas: '100000', evaluarCada: '25000', partidasEval: '800', informe: '5000', paciencia: '0',
    }],
    ['Larga', '300.000 partidas, para cuando no vas a jugar', {
        partidas: '300000', evaluarCada: '50000', partidasEval: '1000', informe: '10000', paciencia: '3',
    }],
];

// [nombre, descripción, valores, necesita modelo de partida]
export const STRATEGIES = [
    ['Empezar de cero', 'Red nueva con aprendizaje y exploración de siempre', {
        desde: '', lr: '0.001', lrFinal: '0.00001', calentamiento: '', epsilon: '0', epsilonFinal: '', ventana: '',
    }, false],
    ['Afinar un modelo', 'Parte de un modelo con learning rate más bajo y algo de exploración (lo que dio v2)', {
        lr: '0.0003', lrFinal: '0.00001', calentamiento: '', epsilon: '0.05', epsilonFinal: '0', ventana: '0.05',
    }, true],
];