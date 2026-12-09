// frontend/src/components/Informes/Repeticion.jsx
import { useCallback, useEffect, useMemo, useState } from 'react';
import './Replay/Replay.css';
import { useGameReplay } from '../../hooks/useGameReports';
import { useShortcuts } from '../../hooks/useShortcuts';
import GameBoard from '../Board/GameBoard';
import SeatBar from '../SeatBar/SeatBar';
import { Notice } from '../ui/Feedback';
import { MY_SEAT, RIVAL_SEAT, paletteFor, seatKey } from '../../constants/gameConstants';
import { stepTrail } from '../../utils/moves';
import { BASE_MS, lastRolls, meterSeries, nextTurn, prevTurn } from './Replay/replay';
import NowPlaying from './Replay/NowPlaying';
import Transport from './Replay/Transport';
import Timeline from './Replay/Timeline';
import ReplayLog from './Replay/ReplayLog';

const NO_PIECES = [];
const ignore = () => {};

/** Reproductor: el índice 0 es antes de empezar y el índice k, tras el registro k. */
const Player = ({ replay }) => {
    const steps = replay.pasos;
    const last = steps.length;
    const [index, setIndex] = useState(0);
    const [playing, setPlaying] = useState(false);
    const [speed, setSpeed] = useState(1);
    const running = playing && index < last;

    useEffect(() => {
        if (!running) return undefined;
        const timer = setTimeout(() => setIndex((i) => Math.min(last, i + 1)), BASE_MS / speed);
        return () => clearTimeout(timer);
    }, [running, index, last, speed]);

    // Estable mientras no cambie la partida: las filas memoizadas del registro no se repintan en cada paso
    const go = useCallback((to) => {
        setPlaying(false);
        setIndex(Math.max(0, Math.min(last, to)));
    }, [last]);

    const turn = (direction) => go(direction > 0 ? nextTurn(steps, index) : prevTurn(steps, index));
    const toggle = () => {
        if (running) {
            setPlaying(false);
            return;
        }
        if (index >= last) setIndex(0);
        setPlaying(true);
    };

    useShortcuts((key) => {
        switch (key) {
            case 'ArrowLeft': go(index - 1); return true;
            case 'ArrowRight': go(index + 1); return true;
            case 'ArrowUp': turn(-1); return true;
            case 'ArrowDown': turn(1); return true;
            case ' ': toggle(); return true;
            case 'Home': go(0); return true;
            case 'End': go(last); return true;
            default: return false;
        }
    });

    const step = index > 0 ? steps[index - 1] : null;
    const before = index > 1 ? steps[index - 2].fichas : replay.inicial;
    const board = step ? step.fichas : replay.inicial;
    // Estela completa del registro: incluye lo que el motor jugó solo (dado forzado, bonos...)
    const trail = step ? stepTrail(before, step.fichas, step.eventos) : null;
    const series = useMemo(() => meterSeries(steps), [steps]);
    const known = steps.some((s) => s.probabilidadGanar != null);
    const value = known ? series[index] : null;
    const delta = known && index > 0 ? series[index] - series[index - 1] : 0;
    const iStart = replay.empieza === replay.yo;
    const palette = paletteFor(iStart);
    const rolls = lastRolls(steps, index);
    const actor = step ? step.jugador : replay.empieza;
    const finished = index === last;

    const seatBar = (seat, key, label, colorName) => (
        <SeatBar
            seat={key}
            label={label}
            colorName={colorName}
            roll={rolls[seat]}
            active={actor === seat}
            waiting={false}
            winner={finished && replay.ganador === seat}
        />
    );

    return (
        <div className="replay" data-starter={iStart ? 'mine' : 'rival'}>
            <div className="replay-main">
                <div className="replay-stage">
                    {seatBar(RIVAL_SEAT, 'rival', 'Rival', palette.rivalName)}
                    <GameBoard
                        myPieces={board[MY_SEAT]}
                        rivalPieces={board[RIVAL_SEAT]}
                        palette={palette}
                        selectablePieces={NO_PIECES}
                        selectedPieceId={null}
                        recommendedPieceId={null}
                        onPieceClick={ignore}
                        trail={trail}
                        speed="replay"
                        label="Tablero de la repetición"
                    />
                    {seatBar(MY_SEAT, 'mine', 'Tú', palette.mineName)}
                </div>
                <Timeline steps={steps} series={series} index={index} onSeek={go} />
            </div>

            <div className="replay-side">
                <section className={`panel replay-deck ${seatKey(actor)}`} aria-label="Paso actual">
                    <NowPlaying step={step} starter={iStart ? 'tú' : 'el rival'} value={value} delta={delta} />
                    <Transport
                        index={index}
                        last={last}
                        running={running}
                        speed={speed}
                        onGo={go}
                        onToggle={toggle}
                        onTurn={turn}
                        onSpeed={setSpeed}
                    />
                </section>
                <ReplayLog steps={steps} index={index} onSeek={go} />
            </div>
        </div>
    );
};

/** Estado de carga con la forma del reproductor (sin saltos de layout al llegar los datos). */
const ReplaySkeleton = () => (
    <div className="replay" aria-busy="true" aria-label="Cargando la partida">
        <div className="replay-main">
            <div className="replay-stage">
                <div className="skeleton skeleton-bar" />
                <div className="skeleton skeleton-board" />
                <div className="skeleton skeleton-bar" />
            </div>
        </div>
        <div className="replay-side">
            <div className="skeleton skeleton-deck" />
        </div>
    </div>
);

/** La partida tal como se jugó, paso a paso, sobre el tablero (sin la red: carga al momento). */
const Repeticion = ({ id }) => {
    const { data, error, loading } = useGameReplay(id);
    if (error) return <Notice tone="danger" role="alert">{error}</Notice>;
    if (loading || !data) return <ReplaySkeleton />;
    if (data.pasos.length === 0) return <Notice tone="info">Esta partida no tiene registros que reproducir.</Notice>;
    return <Player key={id} replay={data} />;
};

export default Repeticion;