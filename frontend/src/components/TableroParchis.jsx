// frontend/src/components/TableroParchis.jsx
import { useState } from 'react';
import './TableroParchis.css';
import { useGame } from '../hooks/useGame';
import { useShortcuts } from '../hooks/useShortcuts';
import { useKeyboardStatus } from '../hooks/useKeyboardStatus';
import { useForGame } from '../hooks/useForGame';
import { useDiceEntry } from '../hooks/useDiceEntry';
import { useBoardDraft } from '../hooks/useBoardDraft';
import GameBoard from './Board/GameBoard';
import SeatBar from './SeatBar/SeatBar';
import Setup from './Setup/Setup';
import Status from './Status/Status';
import KeyboardStatus from './KeyboardStatus/KeyboardStatus';
import Controls from './Controls/Controls';
import RivalPanel from './RivalPanel/RivalPanel';
import DiceInput from './DiceInput/DiceInput';
import DiceGuide from './DiceGuide/DiceGuide';
import OptionsPanel from './OptionsPanel/OptionsPanel';
import Thinking from './Thinking/Thinking';
import WinMeter from './WinMeter/WinMeter';
import LastEvent from './LastEvent/LastEvent';
import AdjustPanel from './Adjust/AdjustPanel';
import AbandonPanel from './Abandon/AbandonPanel';
import { MY_SEAT, RIVAL_SEAT, SEAT_PREFIX, paletteFor, seatKey } from '../constants/gameConstants';
import { cornerRoll, deriveTurnView, parseSetup, stepsToLastRoll } from '../utils/game';

/**
 * Partida en vivo. Las fichas se mueven con el perfil rápido ('live') y sin
 * estela: la estela con sombra queda para la repetición de los informes.
 * `active` = la vista está a la vista: si está oculta (informes), no escucha
 * el teclado; al volver, la partida se revalida con el backend (useGame).
 * KeyboardStatus es fijo (nunca desplaza nada) y `data-keys` colorea el marco del tablero.
 * El registro completo de la partida vive en la repetición; aquí solo se
 * muestra el último movimiento (LastEvent).
 */
const TableroParchis = ({ active = true }) => {
    const {
        game, iStart, error, busy, thinking, start, roll, play, follow, setMaxRotations, adjust, abandon, undo, redo, reset,
    } = useGame(active);
    const board = useBoardDraft(game);
    const dice = useDiceEntry(game, roll);
    const keyboard = useKeyboardStatus(active);
    const [selectedPiece, setSelectedPiece] = useForGame(game, null);
    const [hoveredIndex, setHoveredIndex] = useForGame(game, null);
    const [closing, setClosing] = useForGame(game, false);
    const [stake, setStake] = useState('');
    const [maxRotations, setMaxRotationsInput] = useState('');

    const starterIsMe = iStart ?? true;
    const palette = paletteFor(starterIsMe);
    const playing = Boolean(game) && !game.ganador;
    const adjusting = board.draft !== null;
    const editing = adjusting || closing;
    const meterValue = game?.probabilidadGanar ?? game?.tendencia.at(-1) ?? null;

    const setup = parseSetup(stake, maxRotations);
    const startGame = (meFirst) => {
        if (setup.stakeInvalid || setup.rotationsInvalid) return;
        start(meFirst, setup.amount, setup.rotations);
    };
    const newGame = () => {
        const message = 'Esta partida quedará incompleta: si tiene bote, la banca te pedirá cerrarla. '
            + 'Si alguien salió de la mesa, usa «Abandono». ¿Empezar otra?';
        if (!game.ganador && !window.confirm(message)) return;
        board.close();
        reset();
    };

    const history = game?.historial ?? [];
    const future = game?.porRehacer ?? [];
    const toLastRoll = stepsToLastRoll(history);
    const lastRoll = toLastRoll ? history[history.length - toLastRoll] : null;
    const nextRedo = future[0];
    const previousDice = game?.esperandoDados && nextRedo?.tipo === 'tirada' && nextRedo.jugador === game.jugadorActual
        ? nextRedo.dados
        : null;

    const correctDice = () => {
        if (toLastRoll) undo(toLastRoll);
    };
    const saveAdjust = async () => {
        if (await adjust(board.draft.positions, board.draft.turn)) board.close();
    };

    const handlePieceClick = (clickedId) => {
        const pieceId = turn.aliases[clickedId] ?? clickedId;
        const pieceOptions = turn.decision.opciones.filter((o) => o.ficha === pieceId);
        if (pieceOptions.length === 0) return;
        if (pieceOptions.length === 1) {
            play(pieceOptions[0].indice);
            return;
        }
        setSelectedPiece(pieceId === selectedPiece ? null : pieceId);
    };

    const turn = deriveTurnView({
        game,
        selectedPiece,
        hoveredIndex,
        busy,
        closing,
        thinking,
        onPlay: play,
        onPieceClick: handlePieceClick,
    });

    const { isMyTurn, decision, myDecision, plan, listed, preview, recommended, rivalDecision, rivalChoices, selectablePieces } = turn;
    const guideWait = thinking && Boolean(game?.esperandoDados) && isMyTurn && game.rotadasRestantes > 0;
    const showGuide = !editing && Boolean(game?.esperandoDados) && Boolean(dice.guide) && dice.left > 0;

    // Dados que se están marcando, dibujados sobre los dados del tablero de quien tira
    const entering = playing && !editing && Boolean(game?.esperandoDados);
    const draftFor = (seat) => {
        if (!entering || game.jugadorActual !== seat) return null;
        if (dice.checking) return { dados: dice.checking, mark: 'verdict' };
        if (dice.firstDie !== null) return { dados: [dice.firstDie, null], mark: 'typing' };
        return null;
    };

    const handleKey = (key) => {
        if (busy) return false;

        if (!game) {
            if (key === '1') { startGame(true); return true; }
            if (key === '2') { startGame(false); return true; }
            return false;
        }

        if (adjusting) {
            if (key !== 'Escape') return false;
            board.back();
            return true;
        }

        if (closing) {
            if (key !== 'Escape') return false;
            setClosing(false);
            return true;
        }

        if (key === 'ArrowLeft') {
            if (game.puedeDeshacer) undo();
            return true;
        }
        if (key === 'r' || key === 'R') {
            if (future.length) redo();
            return true;
        }
        if (key === 'Backspace') {
            correctDice();
            return true;
        }
        if (key === 'ArrowRight') {
            if (isMyTurn && recommended) play(recommended.indice);
            return true;
        }
        if (key === 'Escape') {
            dice.cancel();
            setSelectedPiece(null);
            return true;
        }

        const digit = Number(key);

        if (game.esperandoDados) {
            if (guideWait) return false;
            if (dice.checking && key === 'Enter') { dice.confirm(); return true; }
            if (dice.checking && (key === 'g' || key === 'G')) { dice.rotate(); return true; }
            if (key === 'x' || key === 'X') { dice.random(); return true; }
            if (digit >= 1 && digit <= 6) { dice.pick(digit); return true; }
            return false;
        }
        if (!decision) return false;

        if (isMyTurn) {
            if (thinking) return false;
            if (key === 'Enter' && plan.length) { follow(); return true; }
            if (key === ' ' && recommended) { play(recommended.indice); return true; }
            if (digit >= 1 && digit <= Math.min(listed.length, 9)) {
                play(listed[digit - 1].indice);
                return true;
            }
            return false;
        }

        if (!selectedPiece) {
            const pieceId = `${SEAT_PREFIX[RIVAL_SEAT]}${key}`;
            if (selectablePieces.includes(pieceId)) {
                handlePieceClick(pieceId);
                return true;
            }
            return false;
        }
        // Con la ficha rival elegida, el número es el de la flecha: los pasos de la jugada
        const choice = rivalChoices.find((o) => o.pasos === digit);
        if (choice) {
            play(choice.indice);
            return true;
        }
        return false;
    };

    useShortcuts(handleKey, active);

    const view = board.view ?? turn.boardView;

    return (
        <div className="app" data-starter={starterIsMe ? 'mine' : 'rival'} data-keys={keyboard.mode}>
            {error && <div className="notification" role="alert">{error}</div>}

            <aside className="column actions">
                <KeyboardStatus mode={keyboard.mode} />

                {!game ? (
                    <Setup
                        stake={stake}
                        maxRotations={maxRotations}
                        parsed={setup}
                        disabled={busy}
                        onStakeChange={setStake}
                        onMaxRotationsChange={setMaxRotationsInput}
                        onStart={startGame}
                    />
                ) : (
                    <>
                        <Status
                            game={game}
                            busy={busy || editing || thinking}
                            gemsLeft={dice.left}
                            onMaxRotations={setMaxRotations}
                        />

                        <div className={`slot ${seatKey(game.jugadorActual)}`}>
                            {adjusting && (
                                <AdjustPanel
                                    draft={board.draft}
                                    selected={board.selected}
                                    moved={board.moved}
                                    disabled={busy}
                                    onTurn={board.setTurn}
                                    onSave={saveAdjust}
                                    onCancel={board.close}
                                />
                            )}

                            {closing && (
                                <AbandonPanel disabled={busy} onAbandon={abandon} onCancel={() => setClosing(false)} />
                            )}

                            {!editing && game.esperandoDados && (
                                <DiceInput
                                    title={isMyTurn ? 'Tus dados' : 'Dados del rival'}
                                    seat={seatKey(game.jugadorActual)}
                                    firstDie={dice.firstDie}
                                    previous={previousDice}
                                    checking={dice.checking}
                                    verdict={dice.verdict}
                                    rotations={dice.rotations}
                                    left={dice.left}
                                    guide={isMyTurn ? dice.guide : null}
                                    margin={dice.margin}
                                    disabled={busy || guideWait}
                                    onPick={dice.pick}
                                    onRotate={dice.rotate}
                                    onConfirm={dice.confirm}
                                    onCancel={dice.cancel}
                                    onRandom={dice.random}
                                />
                            )}

                            {showGuide && (
                                <DiceGuide
                                    guide={dice.guide}
                                    left={dice.left}
                                    margin={dice.margin}
                                    checking={dice.checking}
                                />
                            )}

                            {!editing && myDecision && thinking && (
                                <Thinking roll={lastRoll} disabled={busy} onCorrect={correctDice} />
                            )}

                            {!editing && myDecision && !thinking && (
                                <OptionsPanel
                                    decision={myDecision}
                                    options={listed}
                                    plan={plan}
                                    recommendedIndex={recommended?.indice ?? null}
                                    highlightedIndex={preview?.indice ?? null}
                                    disabled={busy}
                                    onFollow={follow}
                                    onPlay={play}
                                    onHover={setHoveredIndex}
                                />
                            )}

                            {!editing && rivalDecision && (
                                <RivalPanel decision={rivalDecision} selectedPiece={selectedPiece} />
                            )}
                        </div>

                        <Controls
                            game={game}
                            busy={busy}
                            editing={editing}
                            lastRoll={lastRoll}
                            onUndo={() => undo()}
                            onRedo={() => redo()}
                            onCorrect={correctDice}
                            onAdjust={board.open}
                            onAbandon={() => setClosing(true)}
                            onNewGame={newGame}
                        />
                    </>
                )}
            </aside>

            <section className="stage" aria-label="Tablero">
                <SeatBar
                    seat="rival"
                    label="Rival"
                    colorName={palette.rivalName}
                    roll={game ? cornerRoll(game, RIVAL_SEAT) : null}
                    draft={draftFor(RIVAL_SEAT)}
                    active={playing && !isMyTurn}
                    waiting={Boolean(game?.esperandoDados)}
                    winner={game?.ganador === RIVAL_SEAT}
                />

                <GameBoard
                    myPieces={view.mine}
                    rivalPieces={view.rival}
                    palette={palette}
                    selectablePieces={view.selectable}
                    selectedPieceId={view.selected}
                    recommendedPieceId={view.recommended}
                    onPieceClick={view.onPieceClick}
                    overlay={view.overlay}
                    picker={view.picker}
                    speed="live"
                />

                <SeatBar
                    seat="mine"
                    label="Tú"
                    colorName={palette.mineName}
                    roll={game ? cornerRoll(game, MY_SEAT) : null}
                    draft={draftFor(MY_SEAT)}
                    active={playing && isMyTurn}
                    waiting={Boolean(game?.esperandoDados)}
                    winner={game?.ganador === MY_SEAT}
                />
            </section>

            <aside className="column info">
                <WinMeter value={meterValue} trend={game?.tendencia ?? []} />
                <LastEvent entry={history.at(-1) ?? null} />
            </aside>
        </div>
    );
};

export default TableroParchis;