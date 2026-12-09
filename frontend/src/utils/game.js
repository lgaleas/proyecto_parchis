// frontend/src/utils/game.js
/** Funciones puras sobre el estado que manda el backend. */
import { MY_SEAT, RIVAL_SEAT } from '../constants/gameConstants';
import { parseAmount, parseCount } from './texts';

/** Valida y transforma los campos de configuración de una nueva partida. */
export const parseSetup = (stake, maxRotations) => {
    const parsed = parseAmount(stake);
    const amount = parsed > 0 ? parsed : null; // el backend exige bote > 0 (un 0 daría 422)
    const rotations = parseCount(maxRotations);
    return {
        amount,
        rotations,
        stakeInvalid: stake.trim() !== '' && amount === null,
        rotationsInvalid: rotations === null,
    };
};

/** Jugadas de una ficha rival, de menos a más pasos: el número de tecla es la posición aquí. */
const bySteps = (options) => [...options].sort((a, b) => a.pasos - b.pasos);

/**
 * Registros a deshacer para volver a meter los últimos dados. null si no
 * hay dados en el historial o si después hubo un ajuste manual: corregir
 * unos dados no debe llevarse por delante el ajuste.
 */
export const stepsToLastRoll = (history) => {
    const index = history.findLastIndex((e) => e.tipo !== 'jugada');
    return index >= 0 && history[index].tipo === 'tirada' ? history.length - index : null;
};

/** Últimos dados de un asiento para su esquina; atenuados los ya usados solo mientras decide. */
export const cornerRoll = (game, seat) => {
    const dados = game.ultimosDados[seat];
    if (!dados) return null;
    const deciding = seat === game.jugadorActual && game.decision;
    return { dados, dadosUsados: deciding ? game.dadosUsados : [false, false] };
};

/**
 * El motor ofrece una sola opción cuando dos fichas propias comparten
 * casilla (son intercambiables): tocar cualquiera cuenta como tocar la
 * que tiene la opción.
 */
const buildAliases = (game, decision) => {
    if (!decision) return {};
    const pieces = game.fichas[game.jugadorActual];
    const aliases = {};
    for (const id of new Set(decision.opciones.map((o) => o.ficha))) {
        const origin = pieces.find((p) => p.id === id)?.position;
        for (const p of pieces) {
            if (p.id === id || (origin !== 'home' && p.position === origin)) aliases[p.id] = id;
        }
    }
    return aliases;
};

/**
 * Deriva todas las opciones, plan, recomendadas y el overlay visual del turno actual
 * para mantener `TableroParchis.jsx` libre de transformaciones de negocio.
 */
export const deriveTurnView = ({ game, selectedPiece, hoveredIndex, busy, closing, thinking, onPlay, onPieceClick }) => {
    const decision = game?.decision ?? null;
    const isMyTurn = game?.jugadorActual === MY_SEAT;
    const aliases = buildAliases(game, decision);
    const waitingPlan = thinking && isMyTurn;

    const myDecision = isMyTurn ? decision : null;
    const plan = myDecision?.plan ?? [];
    const myOptions = myDecision?.opciones ?? [];
    const choices = selectedPiece ? myOptions.filter((o) => o.ficha === selectedPiece) : [];
    const listed = choices.length ? choices : myOptions;
    const preview = myOptions.find((o) => o.indice === hoveredIndex) ?? null;
    const recommended = plan[0] ? myOptions.find((o) => o.indice === plan[0].indice) ?? null : null;
    const focusPiece = preview?.ficha ?? (choices.length ? selectedPiece : recommended?.ficha) ?? null;

    const rivalDecision = !isMyTurn ? decision : null;
    const rivalChoices = rivalDecision && selectedPiece
        ? bySteps(rivalDecision.opciones.filter((o) => o.ficha === selectedPiece))
        : [];

    const selectablePieces = decision && !busy && !waitingPlan && !closing ? Object.keys(aliases) : [];

    let overlay = {};
    if (!busy && !closing && !thinking && isMyTurn) {
        overlay = { plan, preview, choices, recommendedIndex: recommended?.indice ?? null, onPick: onPlay };
    } else if (!busy && !closing && rivalDecision) {
        overlay = { choices: rivalChoices, onPick: onPlay };
    }

    return {
        decision,
        isMyTurn,
        aliases,
        myDecision,
        plan,
        listed,
        preview,
        recommended,
        rivalDecision,
        rivalChoices,
        selectablePieces,
        boardView: {
            mine: game?.fichas[MY_SEAT] ?? [],
            rival: game?.fichas[RIVAL_SEAT] ?? [],
            selectable: selectablePieces,
            selected: selectedPiece,
            recommended: isMyTurn && !busy && !thinking && !closing ? focusPiece : null,
            onPieceClick,
            overlay,
            picker: null,
        },
    };
};