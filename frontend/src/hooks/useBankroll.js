// frontend/src/hooks/useBankroll.js
import { useEffect, useState } from 'react';
import { api } from '../api/client';
import { clearSavedSession } from './useGame';

/**
 * Plan de banca y disciplina: se carga al montar.
 * - `save(ajustes)` lo sustituye por el que devuelve el backend tras guardar.
 * - `close(id, ganador)` cierra una partida pendiente como abandono (para
 *   que su bote cuente en la banca viva), limpia la sesión si era la activa
 *   y notifica a `onGameClosed` para refrescar las estadísticas globales.
 */
export const useBankroll = (onGameClosed) => {
    /** @type {[import('../api/client').BankrollPlan | null, Function]} */
    const [plan, setPlan] = useState(null);
    const [error, setError] = useState('');
    const [saving, setSaving] = useState(false);
    const [saveError, setSaveError] = useState('');
    const [closing, setClosing] = useState(false);
    const [closeError, setCloseError] = useState('');

    useEffect(() => {
        const controller = new AbortController();
        api.reports.bankroll(controller.signal).then(
            (data) => {
                if (!controller.signal.aborted) setPlan(data);
            },
            (e) => {
                if (e.name !== 'AbortError' && !controller.signal.aborted) setError(e.message);
            },
        );
        return () => controller.abort();
    }, []);

    const save = async (settings) => {
        setSaving(true);
        setSaveError('');
        try {
            setPlan(await api.reports.saveBankroll(settings));
            return true;
        } catch (e) {
            setSaveError(e.message);
            return false;
        } finally {
            setSaving(false);
        }
    };

    const close = async (id, winner) => {
        setClosing(true);
        setCloseError('');
        try {
            await api.abandon(id, winner);
            clearSavedSession(id);
            setPlan(await api.reports.bankroll());
            onGameClosed?.();
            return true;
        } catch (e) {
            setCloseError(e.message);
            return false;
        } finally {
            setClosing(false);
        }
    };

    return { plan, error, saving, saveError, save, closing, closeError, close };
};