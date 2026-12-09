// frontend/src/hooks/useBoardDraft.js
import { useState } from 'react';
import { MY_SEAT, RIVAL_SEAT } from '../constants/gameConstants';

/** Posición de cada ficha de la partida: { R1: 10, Y2: 'home', R3: 'R4', ... }. */
const positionsOf = (game) => Object.fromEntries(
    Object.values(game.fichas).flat().map((p) => [p.id, p.position]),
);

/** Fichas de un asiento con las posiciones del borrador; las de casa ocupan los huecos del nido en orden. */
const draftPieces = (game, draft, seat) => {
    let slot = 0;
    return game.fichas[seat].map((p) => {
        const position = draft.positions[p.id];
        return { id: p.id, position, homeSlot: position === 'home' ? slot++ : null };
    });
};

const countMoved = (game, draft) => {
    if (!game || !draft) return 0;
    const current = positionsOf(game);
    return Object.entries(draft.positions).filter(([id, position]) => position !== current[id]).length;
};

/**
 * Borrador del modo "ajustar tablero": dónde colocas cada ficha y quién
 * tira después. No toca la partida hasta que se guarda; el backend lo
 * valida con las mismas reglas del motor.
 */
export const useBoardDraft = (game) => {
    const [draft, setDraft] = useState(null); // null = no se está ajustando
    const [selected, setSelected] = useState(null);

    const select = (pieceId) => setSelected((current) => (current === pieceId ? null : pieceId));
    const place = (position) => {
        setDraft((current) => ({ ...current, positions: { ...current.positions, [selected]: position } }));
        setSelected(null);
    };

    const view = game && draft
        ? {
            mine: draftPieces(game, draft, MY_SEAT),
            rival: draftPieces(game, draft, RIVAL_SEAT),
            selectable: selected ? [] : Object.keys(draft.positions),
            selected,
            recommended: null,
            onPieceClick: select,
            overlay: {},
            picker: selected ? { prefix: selected[0], onPick: place } : null,
        }
        : null;

    return {
        draft,
        selected,
        moved: countMoved(game, draft),
        view,
        open: () => {
            if (!game) return;
            setDraft({ positions: positionsOf(game), turn: game.jugadorActual });
            setSelected(null);
        },
        close: () => {
            setDraft(null);
            setSelected(null);
        },
        /** Esc: suelta la ficha elegida o, si no hay ninguna, sale del modo ajuste. */
        back: () => (selected ? setSelected(null) : setDraft(null)),
        select,
        place,
        setTurn: (turn) => setDraft((current) => ({ ...current, turn })),
    };
};