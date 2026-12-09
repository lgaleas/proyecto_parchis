// frontend/src/hooks/useTraining.js
import { useCallback, useEffect, useRef, useState } from 'react';
import { api } from '../api/client';

const POLL_MS = 2000;
const TICK_MS = 1000;

/** Texto tras «Aplicar»: dónde quedó el modelo anterior o por qué no se cambió nada. */
const applyNotice = (model, result) => {
    if (result.sinCambios) return `${model} tiene los mismos pesos que el modelo en uso: no se cambió nada`;
    const saved = result.respaldo ? ` · el anterior quedó guardado en ${result.respaldo}` : '';
    return `${result.modelo} ahora es el modelo que usa la web${saved}`;
};

/**
 * Estado del entrenamiento para la pestaña Entrenamiento: se consulta cada
 * 2 s mientras corre, y el tiempo restante y el transcurrido se descuentan
 * cada segundo entre consulta y consulta (así el reloj no va a saltos).
 * `onStatusChange` sincroniza al instante la barra superior de App.jsx.
 */
export const useTraining = (onStatusChange) => {
    const [status, setStatus] = useState(null);
    const [receivedAt, setReceivedAt] = useState(0);
    const [now, setNow] = useState(() => Date.now());
    const [models, setModels] = useState([]);
    const [system, setSystem] = useState(null);
    const [error, setError] = useState('');
    const [notice, setNotice] = useState('');
    const [busy, setBusy] = useState(false);
    const notifyRef = useRef(onStatusChange);
    const running = status?.corriendo ?? false;

    useEffect(() => {
        notifyRef.current = onStatusChange;
    });

    const accept = useCallback((data) => {
        const stamp = Date.now();
        setStatus(data);
        setReceivedAt(stamp);
        setNow(stamp);
        notifyRef.current?.(data);
    }, []);

    const refresh = useCallback(() => api.training.status().then(accept, (e) => setError(e.message)), [accept]);
    const refreshModels = useCallback(() => api.training.models().then(setModels, (e) => setError(e.message)), []);
    const refreshSystem = useCallback(() => api.training.system().then(setSystem, () => {}), []);

    useEffect(() => {
        refresh();
    }, [refresh]);

    useEffect(() => {
        refreshSystem();
    }, [refreshSystem]);

    useEffect(() => {
        refreshModels();
    }, [running, refreshModels]);

    useEffect(() => {
        if (!running) return undefined;
        const timer = setInterval(refresh, POLL_MS);
        return () => clearInterval(timer);
    }, [running, refresh]);

    useEffect(() => {
        if (!running) return undefined;
        const timer = setInterval(() => setNow(Date.now()), TICK_MS);
        return () => clearInterval(timer);
    }, [running]);

    const since = running ? Math.max(0, (now - receivedAt) / 1000) : 0;
    const eta = running && status?.eta_segundos != null ? Math.max(0, status.eta_segundos - since) : null;
    const elapsed = status?.minutos != null ? status.minutos * 60 + since : null;

    const act = async (operation) => {
        setBusy(true);
        setError('');
        setNotice('');
        try {
            await operation();
            return true;
        } catch (e) {
            setError(e.message);
            return false;
        } finally {
            setBusy(false);
        }
    };

    return {
        status,
        models,
        system,
        error,
        notice,
        busy,
        eta,
        elapsed,
        refreshSystem,
        start: (settings) => act(async () => accept(await api.training.start(settings))),
        stop: (force = false) => act(async () => accept(await api.training.stop(force))),
        remove: () => act(async () => {
            accept(await api.training.remove());
            await refreshModels();
            setNotice('Corrida borrada: ya puedes lanzar otra');
        }),
        apply: (model) => act(async () => {
            const result = await api.training.apply(model);
            setNotice(applyNotice(model, result));
            await refreshModels();
        }),
        removeModel: (model) => act(async () => {
            setModels(await api.training.removeModel(model));
            setNotice(`${model} eliminado`);
        }),
        saveSystem: (settings) => act(async () => {
            setSystem(await api.training.saveSystem(settings));
            setNotice('Ajustes del sistema guardados: los usa todo lo que se lance a partir de ahora');
        }),
    };
};