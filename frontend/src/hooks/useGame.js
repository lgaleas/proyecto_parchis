// frontend/src/hooks/useGame.js
import { useCallback, useEffect, useRef, useState } from 'react';
import { api } from '../api/client';
import { MY_SEAT, RIVAL_SEAT } from '../constants/gameConstants';

const ERROR_MS = 4000; // el aviso de error se cierra solo
const RETRY_DELAY_MS = 120;
const SESSION_KEY = 'parchis:active-session';

const readSavedSession = () => {
    try {
        const raw = sessionStorage.getItem(SESSION_KEY);
        return raw ? JSON.parse(raw) : null;
    } catch {
        return null;
    }
};

export const clearSavedSession = (targetId = null) => {
    try {
        if (!targetId) {
            sessionStorage.removeItem(SESSION_KEY);
            return;
        }
        const saved = readSavedSession();
        if (saved?.id === targetId) sessionStorage.removeItem(SESSION_KEY);
    } catch {
        // modo privado o almacenamiento bloqueado
    }
};

const writeSavedSession = (id, iStart) => {
    try {
        if (!id) sessionStorage.removeItem(SESSION_KEY);
        else sessionStorage.setItem(SESSION_KEY, JSON.stringify({ id, iStart }));
    } catch {
        // modo privado o almacenamiento bloqueado
    }
};

/**
 * Estado de la partida tal como lo devuelve el backend: fichas, consejo de
 * la IA, historial, lo que se puede rehacer, evolución del medidor y
 * últimos dados de cada uno. Aquí no hay reglas del juego ni memoria
 * propia: todo sale del backend. Cada acción devuelve true si se aceptó.
 *
 * - Al recargar la página recupera la sesión en curso (`GET /partidas/{id}`).
 * - `active` = la vista Partida está visible. Al VOLVER a ella (oculta →
 *   visible) se revalida la partida: pudo cambiar fuera (p. ej. cerrada como
 *   abandono desde Banca). Solo se acepta un estado con `revision` MAYOR:
 *   una respuesta lenta nunca pisa un estado más nuevo.
 */
export const useGame = (active = true) => {
    /** @type {[import('../api/client').GameState | null, Function]} */
    const [game, setGame] = useState(null);
    const [iStart, setIStart] = useState(null);
    const [error, setError] = useState('');
    const [busy, setBusy] = useState(false);
    const [retry, setRetry] = useState(0);
    const inFlight = useRef(false);
    const adviceAbort = useRef(null);
    const wasActive = useRef(active);

    const gameId = game?.id;
    const revision = game?.revision;
    const thinking = Boolean(game?.pensando);

    // Restaura la partida activa desde GET /partidas/{id} si se recarga el navegador
    useEffect(() => {
        const saved = readSavedSession();
        if (!saved?.id) return undefined;
        const controller = new AbortController();
        api.get(saved.id, controller.signal).then(
            (data) => {
                if (controller.signal.aborted) return;
                if (data.ganador) clearSavedSession(saved.id);
                setIStart(saved.iStart ?? true);
                setGame(data);
            },
            (e) => {
                if (e.name !== 'AbortError' && !controller.signal.aborted) clearSavedSession();
            },
        );
        return () => controller.abort();
    }, []);

    // Solo al volver a la vista: la partida pudo cambiar fuera de ella
    useEffect(() => {
        const returning = active && !wasActive.current;
        wasActive.current = active;
        if (!returning || !gameId) return undefined;
        const controller = new AbortController();
        api.get(gameId, controller.signal).then(
            (data) => {
                if (controller.signal.aborted || inFlight.current) return;
                setGame((current) => (
                    current?.id === data.id && data.revision > current.revision ? data : current
                ));
                if (data.ganador) clearSavedSession(data.id);
            },
            () => {},
        );
        return () => controller.abort();
    }, [active, gameId]);

    useEffect(() => {
        if (!error) return undefined;
        const timer = setTimeout(() => setError(''), ERROR_MS);
        return () => clearTimeout(timer);
    }, [error]);

    // Pide el consejo del estado actual; cualquier cambio de partida lo aborta y pide el del estado nuevo
    useEffect(() => {
        if (!gameId || !thinking) return undefined;
        const controller = new AbortController();
        let retryTimer = null;
        adviceAbort.current = controller;
        api.advice(gameId, controller.signal).then(
            (data) => {
                if (controller.signal.aborted || inFlight.current) return;
                if (data.id && data.revision === revision) {
                    setGame(data);
                } else if (!data.id) {
                    retryTimer = setTimeout(() => setRetry((n) => n + 1), RETRY_DELAY_MS);
                }
            },
            (e) => {
                if (e.name !== 'AbortError' && !controller.signal.aborted) setError(e.message);
            },
        );
        return () => {
            clearTimeout(retryTimer);
            controller.abort();
            if (adviceAbort.current === controller) adviceAbort.current = null;
        };
    }, [gameId, revision, thinking, retry]);

    const run = useCallback(async (operation) => {
        if (inFlight.current) return null;
        adviceAbort.current?.abort();
        inFlight.current = true;
        setBusy(true);
        setError('');
        try {
            const next = await operation();
            setGame(next);
            if (next?.ganador) clearSavedSession(next.id);
            return next;
        } catch (e) {
            setError(e.message);
            return null;
        } finally {
            inFlight.current = false;
            setBusy(false);
        }
    }, []);

    return {
        game,
        iStart,
        error,
        busy,
        /** La IA aún está calculando el consejo del estado actual. */
        thinking,
        /**
         * Tú siempre eres el asiento de la casilla 1; esto solo decide quién tira primero.
         * `stake` = bote (o null); `maxRotations` = rotadas que decides gastar como máximo.
         */
        start: async (meFirst, stake = null, maxRotations = 0) => {
            const created = await run(() => api.create(meFirst ? MY_SEAT : RIVAL_SEAT, MY_SEAT, stake, maxRotations));
            if (!created) return false;
            setIStart(meFirst);
            writeSavedSession(created.id, meFirst);
            return true;
        },
        /** `dice` = null para tirar al azar; `rotations` = gemas gastadas rotando hasta esos dados. */
        roll: async (dice, rotations = 0) => Boolean(gameId && await run(() => api.roll(gameId, dice, rotations))),
        play: async (index) => Boolean(gameId && await run(() => api.play(gameId, index))),
        /** Registra de golpe todo el plan recomendado de tu tirada. */
        follow: async () => Boolean(gameId && await run(() => api.follow(gameId))),
        /** Sube o baja el máximo de rotadas a mitad de partida. */
        setMaxRotations: async (maximum) => Boolean(gameId && await run(() => api.setMaxRotations(gameId, maximum))),
        /** Coloca las fichas a mano (id -> posición) y dice quién tira ahora. */
        adjust: async (positions, turn) => Boolean(gameId && await run(() => api.adjust(gameId, positions, turn))),
        /** Alguien salió de la mesa: gana `winner` (quien se quedó). Cuenta en banca y estadísticas. */
        abandon: async (winner) => Boolean(gameId && await run(() => api.abandon(gameId, winner))),
        undo: async (steps = 1) => Boolean(gameId && await run(() => api.undo(gameId, steps))),
        redo: async (steps = 1) => Boolean(gameId && await run(() => api.redo(gameId, steps))),
        reset: () => {
            adviceAbort.current?.abort();
            clearSavedSession();
            setGame(null);
            setIStart(null);
        },
    };
};