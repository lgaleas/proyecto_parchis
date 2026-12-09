// frontend/src/hooks/useWalk.js
import { useEffect, useRef, useState } from 'react';
import { forwardPath } from '../utils/boardGeometry';

/**
 * Perfiles de movimiento (ms, múltiplos de 4):
 * - replay: pausado, para seguir la jugada en la repetición;
 * - live: rápido, para no perder tiempo mientras registras en la mesa.
 */
const PROFILES = {
    replay: { hop: 120, min: 48, max: 960 },
    live: { hop: 40, min: 16, max: 240 },
};
const MAX_HOPS = 24; // más casillas = salto de varios registros: se dibuja de golpe
const REDUCED_MOTION = '(prefers-reduced-motion: reduce)';

const reducedMotion = () => window.matchMedia?.(REDUCED_MOTION).matches ?? false;

/** Duración de cada salto: los recorridos largos aceleran para no pasar del máximo del perfil. */
const hopFor = (hops, profile) => Math.max(profile.min, Math.min(profile.hop, Math.floor(profile.max / hops / 4) * 4));

/**
 * Posición que se DIBUJA de una ficha, si está caminando y cuánto dura
 * cada salto (la transición CSS usa ese mismo tiempo).
 * - Avanzar: recorre las casillas una a una.
 * - Salir de casa, volver a casa, deshacer o saltos largos: de golpe.
 * - Si llega otra jugada a mitad del recorrido, sigue desde donde iba.
 * - Con "reducir movimiento" en el sistema, siempre de golpe.
 */
export const useWalk = (pieceId, position, speed = 'replay') => {
    const profile = PROFILES[speed] ?? PROFILES.replay;
    const [shown, setShown] = useState({ position, walking: false, hopMs: profile.hop });
    const current = useRef(position);

    useEffect(() => {
        const from = current.current;
        if (from === position) return undefined;
        const path = forwardPath(pieceId, from, position);
        const walk = Boolean(path) && path.length <= MAX_HOPS && !reducedMotion();
        const cells = walk ? path : [position];
        const hopMs = walk ? hopFor(cells.length, profile) : 0;
        let i = 0;
        const timer = setInterval(() => {
            const cell = cells[i];
            i += 1;
            const done = i === cells.length;
            current.current = cell;
            setShown({ position: cell, walking: !done, hopMs: walk ? hopMs : profile.hop });
            if (done) clearInterval(timer);
        }, hopMs);
        return () => clearInterval(timer);
    }, [pieceId, position, profile]);

    return shown;
};