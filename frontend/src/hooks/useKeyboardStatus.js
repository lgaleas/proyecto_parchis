// frontend/src/hooks/useKeyboardStatus.js
import { useEffect, useState } from 'react';
import { isTypingTarget } from './useShortcuts';

/** 'away' = la ventana no tiene el foco · 'typing' = escribes en un campo · 'ready' = las teclas llegan. */
const readMode = () => {
    if (document.hidden || !document.hasFocus()) return 'away';
    return isTypingTarget(document.activeElement) ? 'typing' : 'ready';
};

const EVENTS = [
    [window, 'focus'],
    [window, 'blur'],
    [document, 'visibilitychange'],
    [document, 'focusin'],
    [document, 'focusout'],
];

/**
 * Estado del teclado para el aviso de la partida: si la página recibe las teclas.
 * Solo importa cuando NO las recibe (`away` o `typing`).
 */
export const useKeyboardStatus = (enabled = true) => {
    const [mode, setMode] = useState(readMode);

    useEffect(() => {
        if (!enabled) return undefined;
        let timer;
        // activeElement solo es el nuevo tras el evento de foco: se lee en el siguiente ciclo
        const update = () => {
            clearTimeout(timer);
            timer = setTimeout(() => setMode(readMode()), 0);
        };
        update();
        EVENTS.forEach(([target, name]) => target.addEventListener(name, update));
        return () => {
            clearTimeout(timer);
            EVENTS.forEach(([target, name]) => target.removeEventListener(name, update));
        };
    }, [enabled]);

    return { mode };
};