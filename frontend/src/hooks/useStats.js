// frontend/src/hooks/useStats.js
import { useCallback, useEffect, useState } from 'react';
import { api } from '../api/client';
import { MEASURE } from '../utils/informes';

const POLL_MS = 1000;

/**
 * Las estadísticas en dos velocidades:
 * - al abrir llega lo rápido (nunca usa la red), con las partidas que ya
 *   estaban medidas; las que falten dejan el informe «desactualizado»;
 * - `update()` (botón «Actualizar») mide las que falten. Mientras tanto se
 *   consulta el progreso cada segundo y, al terminar, el informe se completa.
 * - `refresh()` recarga el informe rápido (p. ej. tras cerrar una partida pendiente en Banca).
 */
export const useStats = (incomplete) => {
    const [quick, setQuick] = useState({ key: null, data: null, error: '' });
    const [fresh, setFresh] = useState(null);      // { key, data } que trajo «Actualizar»
    const [running, setRunning] = useState(null);  // `incomplete` de la medición en curso (null = ninguna)
    const [failure, setFailure] = useState(null);  // { incomplete, message }
    const [progress, setProgress] = useState(null);
    const [version, setVersion] = useState(0);

    const requestKey = `${incomplete}:${version}`;

    useEffect(() => {
        const controller = new AbortController();
        api.reports.quick(incomplete, controller.signal).then(
            (data) => {
                if (!controller.signal.aborted) setQuick({ key: requestKey, data, error: '' });
            },
            (e) => {
                if (e.name !== 'AbortError' && !controller.signal.aborted) {
                    setQuick({ key: requestKey, data: null, error: e.message });
                }
            },
        );
        return () => controller.abort();
    }, [incomplete, requestKey]);

    useEffect(() => {
        if (running === null) return undefined;
        let alive = true;
        const poll = () => api.reports.progress(running).then(
            (p) => { if (alive) setProgress(p); },
            () => {},
        );
        poll();
        const timer = setInterval(poll, POLL_MS);
        return () => {
            alive = false;
            clearInterval(timer);
        };
    }, [running]);

    const update = useCallback(() => {
        if (running !== null) return;
        const target = incomplete;
        const targetKey = requestKey;
        setRunning(target);
        setFailure(null);
        setProgress(null);
        api.reports.measured(target)
            .then(
                (data) => setFresh({ key: targetKey, data }),
                (e) => setFailure({ incomplete: target, message: e.message }),
            )
            .finally(() => setRunning(null));
    }, [running, incomplete, requestKey]);

    const refresh = useCallback(() => setVersion((v) => v + 1), []);

    const currentQuick = quick.key === requestKey ? quick.data : null;
    const currentError = quick.key === requestKey ? quick.error : '';
    const data = fresh?.key === requestKey ? fresh.data : currentQuick;

    let measure = MEASURE.OK;
    if (data && !data.modelo) measure = MEASURE.NONE;
    else if (running === incomplete) measure = MEASURE.RUNNING;
    else if (data && data.medicion.medidas < data.medicion.total) measure = MEASURE.STALE;

    return {
        data,
        loading: !data && !currentError,
        error: data ? '' : currentError,
        measure,
        busy: running !== null,
        progress: running === incomplete ? progress : null,
        updateError: failure?.incomplete === incomplete ? failure.message : '',
        update,
        refresh,
    };
};