// frontend/src/hooks/useTrainingPulse.js
import { useEffect, useState } from 'react';
import { api } from '../api/client';

const RUNNING_MS = 5000;
const IDLE_MS = 20000;

/**
 * Lo mínimo del entrenamiento para el resto de la app (barra superior y
 * aviso en la partida): si corre, cuánto lleva y cuánto le queda.
 * Cuando `enabled` es false (la pestaña Entrenamiento está abierta y ya
 * hace su propio sondeo cada 2 s), se pausa este temporizador y el estado
 * se sincroniza mediante `sync(status)` sin duplicar peticiones HTTP.
 */
export const useTrainingPulse = (enabled = true) => {
    const [status, setStatus] = useState(null);

    useEffect(() => {
        if (!enabled) return undefined;
        let alive = true;
        let timer;
        const tick = () => api.training.status().then(
            (data) => {
                if (!alive) return;
                setStatus(data);
                timer = setTimeout(tick, data.corriendo ? RUNNING_MS : IDLE_MS);
            },
            () => {
                if (alive) timer = setTimeout(tick, IDLE_MS);
            },
        );
        tick();
        return () => {
            alive = false;
            clearTimeout(timer);
        };
    }, [enabled]);

    const running = Boolean(status?.corriendo);
    return {
        running,
        progress: running && status.total ? (status.partidas ?? 0) / status.total : null,
        eta: running ? status.eta_segundos ?? null : null,
        sync: setStatus,
    };
};