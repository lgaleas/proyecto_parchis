// frontend/src/hooks/useAppRecord.js
import { useState } from 'react';
import { api } from '../api/client';

/**
 * Guardar o borrar tu registro de la app. Al terminar bien llama a `onDone`
 * (la pantalla recarga las estadísticas, que traen el bloque `registro`).
 */
export const useAppRecord = (onDone) => {
    const [saving, setSaving] = useState(false);
    const [error, setError] = useState('');

    const run = async (operation) => {
        setSaving(true);
        setError('');
        try {
            await operation();
            onDone?.();
            return true;
        } catch (e) {
            setError(e.message);
            return false;
        } finally {
            setSaving(false);
        }
    };

    return {
        saving,
        error,
        save: (games, wins) => run(() => api.reports.saveRecord(games, wins)),
        clear: () => run(api.reports.clearRecord),
    };
};