// frontend/src/hooks/useShortcuts.js
import { useEffect, useRef } from 'react';

/** ¿El foco está en un campo de texto? Ahí no hay atajos: teclear "1M" no debe empezar la partida. */
export const isTypingTarget = (target) => target?.tagName === 'INPUT' || target?.tagName === 'TEXTAREA';

/**
 * Atajos de teclado globales. `onKey(key)` devuelve true si la tecla se
 * usó: entonces se cancela su efecto por defecto (así Enter no "pulsa"
 * además el botón que tenga el foco y la jugada no se envía dos veces).
 * Mientras escribes en un campo de texto no hay atajos; Esc suelta el campo
 * y devuelve el teclado al tablero.
 *
 * Con `enabled = false` (la vista está oculta) no se escucha nada. El
 * listener siempre llama a la versión más reciente de `onKey`.
 */
export const useShortcuts = (onKey, enabled = true) => {
    const latest = useRef(onKey);

    useEffect(() => {
        latest.current = onKey;
    });

    useEffect(() => {
        if (!enabled) return undefined;
        const listener = (event) => {
            if (event.ctrlKey || event.metaKey || event.altKey || event.repeat) return;
            if (isTypingTarget(event.target)) {
                if (event.key === 'Escape') event.target.blur();
                return;
            }
            if (latest.current(event.key)) event.preventDefault();
        };
        window.addEventListener('keydown', listener);
        return () => window.removeEventListener('keydown', listener);
    }, [enabled]);
};