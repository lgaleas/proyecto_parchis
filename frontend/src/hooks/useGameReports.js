// frontend/src/hooks/useGameReports.js
import { useCallback, useEffect, useRef, useState } from 'react';
import { api } from '../api/client';
import { useRequest } from './useRequest';

const JOB_POLL_MS = 1500;

/** Suerte y errores de una partida (el backend la mide si hace falta). */
export const useGameReport = (id) => useRequest(api.reports.game, id);

/** La partida paso a paso, sin la red (al momento). */
export const useGameReplay = (id) => useRequest(api.reports.replay, id);

/**
 * Orquestador de los informes lentos de `backend/app/api/trabajos.py`.
 * Consulta el estado inicial al montar, hace polling cada 1.5 s mientras
 * `estado === 'corriendo'` y ejecuta `onDone(resultado)` cuando termina.
 * Privado: los componentes usan los hooks concretos de abajo.
 */
const useJob = (getJob, startJob, onDone) => {
    const [job, setJob] = useState(null);
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState('');
    const prevState = useRef(null);
    const onDoneRef = useRef(onDone);

    useEffect(() => {
        onDoneRef.current = onDone;
    });

    const accept = useCallback((data) => {
        if (prevState.current === 'corriendo' && data.estado === 'terminado' && data.resultado) {
            onDoneRef.current?.(data.resultado);
        }
        prevState.current = data.estado;
        setJob(data);
    }, []);

    useEffect(() => {
        let alive = true;
        prevState.current = null;
        setJob(null);
        setError('');
        getJob().then(
            (data) => { if (alive) accept(data); },
            (e) => { if (alive) setError(e.message); },
        );
        return () => { alive = false; };
    }, [getJob, accept]);

    const running = job?.estado === 'corriendo';

    useEffect(() => {
        if (!running) return undefined;
        let alive = true;
        const timer = setInterval(() => {
            getJob().then(
                (data) => { if (alive) accept(data); },
                (e) => { if (alive) setError(e.message); },
            );
        }, JOB_POLL_MS);
        return () => {
            alive = false;
            clearInterval(timer);
        };
    }, [running, getJob, accept]);

    const run = async (body) => {
        setBusy(true);
        setError('');
        try {
            accept(await startJob(body));
            return true;
        } catch (e) {
            setError(e.message);
            return false;
        } finally {
            setBusy(false);
        }
    };

    return {
        job,
        running,
        busy: busy || running,
        error: error || (job?.estado === 'error' ? job.mensaje : ''),
        run,
    };
};

/** Análisis simulado de una partida (`POST /informes/partidas/{id}/analisis`). */
export const useGameAnalysis = (id, onDone) => {
    const getJob = useCallback(() => api.reports.jobs.analysis(id), [id]);
    const startJob = useCallback((body) => api.reports.jobs.runAnalysis(id, body), [id]);
    return useJob(getJob, startJob, onDone);
};

/** Calibración del medidor (`POST /informes/calibracion`). */
export const useCalibrationJob = (onDone) => useJob(
    api.reports.jobs.calibration,
    api.reports.jobs.runCalibration,
    onDone,
);

/** Calibración del precio de las gemas (`POST /informes/gemas`). */
export const useGemsJob = (onDone) => useJob(
    api.reports.jobs.gems,
    api.reports.jobs.runGems,
    onDone,
);

/** Fuerza de un modelo en partidas por pares (`POST /informes/fuerza`). */
export const useStrengthJob = (onDone) => useJob(
    api.reports.jobs.strength,
    api.reports.jobs.runStrength,
    onDone,
);

/** Dónde deciden distinto dos modelos (`POST /informes/comparacion`). */
export const useComparisonJob = (onDone) => useJob(
    api.reports.jobs.comparison,
    api.reports.jobs.runComparison,
    onDone,
);

/** Ritmo del autojuego, barrido de procesos o consejo de la web (`POST /informes/rendimiento`). */
export const usePerformanceJob = (onDone) => useJob(
    api.reports.jobs.performance,
    api.reports.jobs.runPerformance,
    onDone,
);