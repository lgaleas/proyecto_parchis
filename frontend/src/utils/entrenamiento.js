// frontend/src/utils/entrenamiento.js
/**
 * Reglas de la pestaña Entrenamiento, sin interfaz: validación y armado
 * del formulario, estimación de duración, plan de corrida, avisos y veredictos.
 * Los rangos de NUMBERS son los mismos que valida TrainingRequest en el backend.
 *
 * Procesos: con el campo vacío manda el backend (app/paralelo.py: lo elegido
 * en Sistema, PARCHIS_PROCESOS, el barrido de rendimiento o todos los hilos).
 * Para estimar, los procesos se cuentan como núcleos físicos equivalentes:
 * cada hilo SMT de más suma `rendimientoSMT` (medido en el barrido).
 */

export const MAX_PLAN_ITEMS = 40;
export const VERDICT_ICON = { success: 'trend-up', danger: 'trend-down', '': 'info' };

const COLLAPSE_STD = 0.05;
const HEAVY_EVAL_GAMES = { 1: 500, 2: 300 };
const SMALL_EVAL_GAMES = 200;
const DEFAULT_MODEL_PATH = 'models/parchis.pt';
const PROTECTED_DIRS = /^models\/(respaldos|_trabajo)(\/|$)/;
const CANDIDATE_NAME = /^models\/candidatos\/v(\d+)\.pt$/;
const FALLBACK_RATE = 0.9;                     // partidas/s por núcleo con rasgos v6 (7,1 con 8 procesos), hasta medir
const SMT_SHARE = 0.3;                         // lo que aporta un hilo SMT de más si el backend no lo ha medido
const DEPTH_COST = { 0: 1, 1: 25, 2: 150 };    // coste de una partida de evaluación frente a la profundidad 0 (aprox.)

export const NUMBERS = {
    partidas: { label: 'Partidas de autojuego', min: 1, integer: true },
    evaluarCada: { label: 'Evaluar cada (partidas)', min: 1, integer: true },
    partidasEval: { label: 'Partidas por evaluación', min: 2, integer: true, hint: 'Por pares con los colores cambiados y semillas nuevas en cada evaluación.' },
    informe: { label: 'Informe cada (partidas)', min: 1, integer: true },
    procesos: { label: 'Procesos', min: 1, max: 128, integer: true, optional: true },
    lr: { label: 'Learning rate inicial', min: 0, strict: true },
    lrFinal: { label: 'Learning rate final', min: 0, strict: true },
    calentamiento: { label: 'Calentamiento (partidas)', min: 0, integer: true, optional: true, hint: 'Vacío = automático (5% al partir de un modelo)' },
    lambdaTD: { label: 'Lambda (TD)', min: 0, max: 1 },
    decaimiento: { label: 'Weight decay', min: 0, hint: '0 = desactivado' },
    recorteGrad: { label: 'Recorte del gradiente', min: 0, hint: '0 = sin recorte' },
    paciencia: { label: 'Paciencia (evaluaciones)', min: 0, integer: true, hint: '0 = no parar antes' },
    epsilon: { label: 'Exploración inicial', min: 0, max: 1 },
    epsilonFinal: { label: 'Exploración final', min: 0, max: 1, optional: true, hint: 'Vacío = la misma' },
    ventana: { label: 'Ventana de exploración', min: 0, strict: true, optional: true, hint: '0.05 = finales a ≤ 5 puntos; vacío = cualquiera' },
    lote: { label: 'Tamaño de lote', min: 8, max: 8192, integer: true },
    oculta: { label: 'Neuronas por capa', min: 8, max: 2048, integer: true, hint: 'Solo con red nueva' },
    partidasPorTarea: { label: 'Partidas por tarea', min: 1, integer: true, hint: 'Más = menos reparto de pesos por ronda' },
    semilla: { label: 'Semilla', integer: true },
};

export const BASIC_KEYS = ['partidas', 'evaluarCada', 'partidasEval', 'informe', 'procesos'];
export const ADVANCED_KEYS = [
    'lr', 'lrFinal', 'calentamiento', 'lambdaTD', 'decaimiento', 'recorteGrad', 'paciencia', 'epsilon',
    'epsilonFinal', 'ventana', 'lote', 'oculta', 'partidasPorTarea', 'semilla',
];

const DEFAULTS = {
    modelo: 'models/candidatos/nuevo.pt',
    desde: '',
    profundidad: 0,
    perdida: 'bce',
    dispositivo: 'cpu',
    partidas: '100000',
    evaluarCada: '25000',
    partidasEval: '800',
    informe: '5000',
    procesos: '',
    lr: '0.001',
    lrFinal: '0.00001',
    calentamiento: '',
    lambdaTD: '0.7',
    decaimiento: '0',
    recorteGrad: '1',
    paciencia: '0',
    epsilon: '0',
    epsilonFinal: '',
    ventana: '',
    lote: '64',
    oculta: '256',
    partidasPorTarea: '16',
    semilla: '0',
};

// --- Formulario ---

const isValid = (spec, text) => {
    if (text.trim() === '') return Boolean(spec.optional);
    const value = Number(text);
    if (!Number.isFinite(value) || (spec.integer && !Number.isInteger(value))) return false;
    const { min = -Infinity, max = Infinity, strict = false } = spec;
    return (strict ? value > min : value >= min) && value <= max;
};

/** Cuerpo del POST /entrenamiento (lo vacío va a null: el backend usa su valor por defecto) y campos inválidos. */
export const parseForm = (form) => {
    const invalid = Object.keys(NUMBERS).filter((key) => !isValid(NUMBERS[key], form[key]));
    const modelo = form.modelo.trim();
    if (!modelo.endsWith('.pt') || !modelo.startsWith('models/') || modelo.includes('..')) {
        invalid.push('modelo');
    }
    const numbers = Object.fromEntries(
        Object.keys(NUMBERS).map((key) => [key, form[key].trim() === '' ? null : Number(form[key])]),
    );
    return {
        invalid,
        body: {
            ...numbers,
            modelo,
            desde: form.desde || null,
            continuar: false,
            profundidad: form.profundidad,
            perdida: form.perdida,
            dispositivo: form.dispositivo,
        },
    };
};

/** El siguiente nombre libre: models/candidatos/vN.pt. */
const nextCandidate = (models) => {
    const numbers = models.map((m) => CANDIDATE_NAME.exec(m.ruta)).filter(Boolean).map((m) => Number(m[1]));
    return `models/candidatos/v${numbers.length ? Math.max(...numbers) + 1 : 1}.pt`;
};

/** Lo habitual: partir del modelo en uso y guardar en el siguiente candidato libre. */
export const initialForm = (models) => {
    const inUse = models.find((m) => m.enUso && m.compatible);
    return { ...DEFAULTS, modelo: nextCandidate(models), desde: inUse ? inUse.ruta : '' };
};

/**
 * Por qué no se puede entrenar hacia ese destino; null si se puede.
 * Sincronizado con `modelos.validate_destination` del backend.
 */
export const destinationProblem = (destination, source, models) => {
    if (!destination.endsWith('.pt')) return 'El modelo debe ser un archivo .pt';
    if (!destination.startsWith('models/') || destination.includes('..')) return 'El modelo debe estar dentro de models/';
    const inUse = models.find((m) => m.enUso)?.ruta ?? DEFAULT_MODEL_PATH;
    if (destination === inUse || destination === DEFAULT_MODEL_PATH) {
        return 'Ese es el modelo que usa la web: entrena con otro nombre y luego pulsa «Aplicar».';
    }
    if (PROTECTED_DIRS.test(destination)) return 'No se puede entrenar hacia respaldos/ ni hacia _trabajo/.';
    if (destination === 'models/dados.pt' || destination.endsWith('/dados.pt')) return 'dados.pt es el lector de dados: elige otro nombre.';
    const exists = models.some((m) => m.ruta === destination);
    if (exists && source !== destination) return 'Ese nombre ya existe: elige otro o «Parte de» ese mismo modelo para continuarlo.';
    return null;
};

/** Procesos de la corrida: los del campo o, vacío, los que decide el backend. */
const processesOf = (form, system) => Number(form.procesos) || system?.procesos || 1;

/**
 * Núcleos físicos equivalentes con `count` procesos (la misma cuenta que
 * paralelo.capacity en el backend): hasta los núcleos físicos cuenta cada
 * proceso entero, los hilos SMT de más suman `rendimientoSMT` y más allá de
 * los hilos lógicos no se suma nada.
 */
const capacityOf = (count, system) => {
    const physical = system?.nucleosFisicos ?? count;
    const logical = system?.nucleosLogicos ?? physical;
    const share = system?.rendimientoSMT ?? SMT_SHARE;
    return Math.min(count, physical) + share * Math.max(0, Math.min(count, logical) - physical);
};

/**
 * Cuánto durará la corrida, antes de lanzarla. El ritmo por núcleo
 * equivalente sale de la última corrida (o de FALLBACK_RATE si no hay). La
 * evaluación se escala desde la última medida con la misma profundidad o,
 * si no la hay, con el coste aproximado de cada profundidad.
 */
export const estimateRun = (form, status, system) => {
    const games = Number(form.partidas);
    const every = Number(form.evaluarCada);
    const evalGames = Number(form.partidasEval);
    if (!(games > 0 && every > 0 && evalGames >= 2)) return null;
    const effective = Math.max(1, capacityOf(processesOf(form, system), system));
    const measured = status?.ritmo_por_proceso ?? null;
    const rate = (measured ?? FALLBACK_RATE) * effective;
    const evaluations = Math.ceil(games / every) + 1;
    const last = status?.args;
    let perEval;
    let fromLast = false;
    if (status?.ultima_evaluacion_segundos && last?.partidas_eval && last.profundidad === form.profundidad) {
        const lastEffective = Math.max(1, capacityOf(last.procesos ?? processesOf(form, system), system));
        perEval = status.ultima_evaluacion_segundos * (evalGames / last.partidas_eval) * (lastEffective / effective);
        fromLast = true;
    } else {
        perEval = (2 * evalGames * DEPTH_COST[form.profundidad]) / rate;
    }
    const selfPlay = games / rate;
    return {
        seconds: selfPlay + evaluations * perEval,
        selfPlay,
        evaluation: evaluations * perEval,
        evaluations,
        rate,
        rough: measured == null || (form.profundidad > 0 && !fromLast),
    };
};

export const warningsOf = (form, system) => {
    const found = [];
    const logical = system?.nucleosLogicos;
    const count = processesOf(form, system);
    if (logical && count > logical) {
        found.push(`${count} procesos con ${logical} hilos en el contenedor: los de más no suman y cada uno ocupa su memoria.`);
    }
    if (Number(form.evaluarCada) >= Number(form.partidas)) {
        found.push('Solo habrá una evaluación, al final: no se podrá elegir campeón a mitad de corrida.');
    }
    if (Number(form.partidasEval) < SMALL_EVAL_GAMES) {
        found.push(`Con menos de ${SMALL_EVAL_GAMES} partidas por evaluación el margen es tan grande que casi nunca habrá nuevo campeón.`);
    }
    if (form.profundidad > 0 && Number(form.partidasEval) > HEAVY_EVAL_GAMES[form.profundidad]) {
        found.push(`A profundidad ${form.profundidad} cada partida de evaluación tarda mucho: con más de `
            + `${HEAVY_EVAL_GAMES[form.profundidad]} por evaluación la corrida se alarga horas.`);
    }
    return found;
};

// --- Estado de la corrida, trazas y veredictos ---

/** Serie de un gráfico de líneas a partir de las filas de métricas. */
export const trace = (rows, key, tone, id) => ({
    id,
    tone,
    dots: rows.length <= 60,
    points: rows.filter((row) => row[key] != null).map((row) => [row.partidas, row[key]]),
});

/** Avisos sobre la última ventana de métricas. */
export const alertsOf = (last) => {
    if (!last) return [];
    const found = [];
    if (last.valor_desv != null && last.valor_desv < COLLAPSE_STD) {
        found.push('La desviación del valor predicho es casi 0: la red predice siempre lo mismo (colapso).');
    }
    if (last.sin_alinear > 0) {
        found.push(`${last.sin_alinear} partidas con la exploración sin alinear: el corte de traza TD se descartó en ellas.`);
    }
    if (last.sin_terminar > 0) {
        found.push(`${last.sin_terminar} partidas se cortaron sin ganador (límite de pasos).`);
    }
    return found;
};

/** [tono, texto] de la prueba final: ¿mejoró la corrida frente a la red de partida? */
export const finalVerdict = (row) => {
    if (row.vs_campeon - row.margen_campeon > 0.5) return ['success', 'mejoró'];
    if (row.vs_campeon + row.margen_campeon < 0.5) return ['danger', 'empeoró'];
    return ['', 'sin diferencia'];
};

/** [tono, texto, icono] de la prueba final. */
export const verdictOf = (row) => {
    const [tone, text] = finalVerdict(row);
    return [tone, text, VERDICT_ICON[tone]];
};

/** Construye los hitos del plan de evaluaciones de una corrida (`RunPlan.jsx`). */
export const buildRunPlan = (status) => {
    const args = status?.args;
    if (!args?.evaluar_cada || !args?.partidas) return null;
    const points = [];
    for (let p = args.evaluar_cada; p < args.partidas; p += args.evaluar_cada) points.push(p);
    points.push(args.partidas);
    if (points.length > MAX_PLAN_ITEMS) return null;

    const done = status.evaluaciones.filter((row) => row.fase === 'entrenamiento');
    const final = status.evaluaciones.find((row) => row.fase === 'final') ?? null;
    const played = status.partidas ?? 0;
    const evaluating = status.corriendo && status.fase === 'evaluacion';
    const next = points.find((p) => p > played) ?? null;

    return {
        items: points.map((at, i) => {
            let state = 'pending';
            if (i < done.length) state = 'done';
            else if (i === done.length && evaluating) state = 'current';
            return { number: i + 1, at, row: done[i] ?? null, state };
        }),
        final,
        finalChip: final ? verdictOf(final) : null,
        finalState: final ? 'done' : (status.fase === 'prueba_final' ? 'current' : 'pending'),
        remainingToNext: status.corriendo && status.fase === 'autojuego' && next != null ? next - played : null,
        rate: status.ritmo_autojuego ?? null,
    };
};