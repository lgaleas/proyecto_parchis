// frontend/src/hooks/useCopy.js
import { useEffect, useRef, useState } from 'react';

const RESET_MS = 2000;

/** Respaldo para páginas sin contexto seguro (p. ej. abierta por IP de red local). */
const legacyCopy = (text) => {
    const area = document.createElement('textarea');
    area.value = text;
    area.setAttribute('readonly', '');
    area.style.position = 'fixed';
    area.style.opacity = '0';
    document.body.appendChild(area);
    area.select();
    let ok = false;
    try {
        ok = document.execCommand('copy');
    } catch {
        ok = false;
    }
    area.remove();
    return ok;
};

const writeClipboard = async (text) => {
    if (navigator.clipboard?.writeText) {
        try {
            await navigator.clipboard.writeText(text);
            return true;
        } catch {
            // sin permiso: se prueba el respaldo
        }
    }
    return legacyCopy(text);
};

/**
 * Copia texto al portapapeles. `status` = 'idle' | 'copied' | 'error' y
 * vuelve solo a 'idle' a los 2 s. `copy(text)` devuelve true si se copió.
 */
export const useCopy = () => {
    const [status, setStatus] = useState('idle');
    const timer = useRef(null);

    useEffect(() => () => clearTimeout(timer.current), []);

    const copy = async (text) => {
        const ok = await writeClipboard(text);
        setStatus(ok ? 'copied' : 'error');
        clearTimeout(timer.current);
        timer.current = setTimeout(() => setStatus('idle'), RESET_MS);
        return ok;
    };

    return { status, copy };
};