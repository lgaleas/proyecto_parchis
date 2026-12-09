import { findRoll, isRotate, marginFor } from '../utils/dice';
import { useForGame } from './useForGame';

/**
 * Marcar dados. Dos toques registran la tirada, salvo que compense rotar
 * (solo con guía: en tu turno y con gemas); entonces queda `checking` para
 * el veredicto. Si tras un "rótala" pones otros dados (o al azar), se da
 * por hecho que rotaste: la gema se anota sola. `onRoll(dados, gemas)`.
 */
export const useDiceEntry = (game, onRoll) => {
    const [firstDie, setFirstDie] = useForGame(game, null);
    const [checking, setChecking] = useForGame(game, null); // dados que piden rotar, aún sin registrar
    const [rotations, setRotations] = useForGame(game, 0);  // gemas gastadas en la tirada en curso

    const guide = game?.guiaDados ?? null;
    const left = (game?.rotadasRestantes ?? 0) - rotations;
    const margin = marginFor(guide, left);
    // Gemas que llevarán los próximos dados: las marcadas más la del "rótala" sin registrar
    const spent = rotations + (checking ? 1 : 0);

    const pick = (value) => {
        if (firstDie === null) {
            setRotations(spent);
            setChecking(null);
            setFirstDie(value);
            return;
        }
        const dice = [firstDie, value];
        setFirstDie(null);
        const verdict = findRoll(guide, dice);
        if (verdict && isRotate(verdict, margin)) setChecking(dice);
        else onRoll(dice, rotations);
    };

    return {
        guide,
        firstDie,
        checking,
        rotations,
        left,
        margin,
        verdict: checking ? findRoll(guide, checking) : null,
        pick,
        confirm: () => { if (checking) onRoll(checking, rotations); },
        random: () => onRoll(null, spent),
        rotate: () => { setChecking(null); setRotations(rotations + 1); },
        cancel: () => { setFirstDie(null); setChecking(null); setRotations(0); },
    };
};