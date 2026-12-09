// frontend/src/hooks/useRequest.js
import { useEffect, useState } from 'react';

/**
 * Lectura del backend (informes): pide `fetcher(arg, signal)` cada vez que cambia
 * `arg`, abortando la petición anterior si aún seguía en vuelo.
 * `arg === null` = no pedir nada. `fetcher` tiene que ser estable (una función de `api`).
 */
export const useRequest = (fetcher, arg) => {
    const [result, setResult] = useState({ arg: undefined, data: null, error: '' });

    useEffect(() => {
        if (arg === null) return undefined;
        const controller = new AbortController();
        fetcher(arg, controller.signal).then(
            (data) => {
                if (!controller.signal.aborted) setResult({ arg, data, error: '' });
            },
            (e) => {
                if (e.name !== 'AbortError' && !controller.signal.aborted) {
                    setResult({ arg, data: null, error: e.message });
                }
            },
        );
        return () => controller.abort();
    }, [fetcher, arg]);

    const current = result.arg === arg;
    return {
        data: current ? result.data : null,
        error: current ? result.error : '',
        loading: arg !== null && !current,
    };
};