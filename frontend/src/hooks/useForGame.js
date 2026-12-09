// frontend/src/hooks/useForGame.js
import { useState } from 'react';

/**
 * Estado ligado a un estado concreto de la partida: si la partida cambia
 * (nueva tirada, jugada, deshacer), vuelve solo a `initial`. Así una ficha
 * elegida o un dado a medio marcar nunca sobreviven a otra jugada.
 * Se compara por `id:revision` y no por el objeto: cuando llega el consejo
 * de la IA el objeto cambia pero la partida no, y lo que escribes se queda.
 */
export const useForGame = (game, initial) => {
    const key = game ? `${game.id}:${game.revision}` : null;
    const [slot, setSlot] = useState({ key: null, value: initial });
    const value = slot.key === key ? slot.value : initial;
    const set = (next) => setSlot({ key, value: next });
    return [value, set];
};