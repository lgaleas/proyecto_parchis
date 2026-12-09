// frontend/src/components/Informes/Replay/ReplayLog.jsx
import { memo, useState } from 'react';
import Icon from '../../Icon/Icon';
import { seatKey } from '../../../constants/gameConstants';
import { describeEntry } from '../../../utils/texts';
import { MARKS, markOf } from './replay';

const PAGE_SIZE = 10;

/**
 * Una fila del registro. `step` = null es el inicio de la partida (posición 0).
 * Solo se vuelve a pintar si cambia que sea la actual. La P(ganar) ya está en la línea de tiempo.
 */
const Row = memo(({ step, position, current, onSeek }) => {
    const mark = step ? markOf(step) : null;
    const kind = step ? `${step.tipo} ${seatKey(step.jugador)}` : 'start';
    return (
        <li>
            <button
                type="button"
                className={`log-row ${kind}`}
                aria-current={current ? 'step' : undefined}
                onClick={() => onSeek(position)}
            >
                <span className="log-num tabular">{step ? step.numero : 0}</span>
                {step && <span className="dot" aria-hidden="true" />}
                <span className="log-text">{step ? describeEntry(step) : 'Inicio de la partida'}</span>
                {mark && (
                    <span className={`log-mark ${mark}`} title={MARKS[mark].label}>
                        <Icon name={MARKS[mark].icon} size={12} />
                    </span>
                )}
            </button>
        </li>
    );
});

/**
 * Registro navegable y paginado (10 filas por página). Cada tirada abre un turno
 * y sus jugadas cuelgan debajo. La página sigue al paso actual; si pasas de página
 * a mano, «Ir al actual» vuelve a él. El inicio cuenta como la fila 0.
 */
const ReplayLog = ({ steps, index, onSeek }) => {
    const total = steps.length + 1;
    const pages = Math.ceil(total / PAGE_SIZE);
    const followed = Math.floor(index / PAGE_SIZE);
    // La página elegida a mano solo vale para el paso en el que se eligió: al cambiar de paso vuelve a seguirlo
    const [manual, setManual] = useState({ index: null, page: 0 });
    const page = manual.index === index ? manual.page : followed;
    const goPage = (to) => setManual({ index, page: Math.max(0, Math.min(pages - 1, to)) });

    const from = page * PAGE_SIZE;
    const to = Math.min(total, from + PAGE_SIZE);
    const positions = Array.from({ length: to - from }, (_, k) => from + k);

    return (
        <section className="panel replay-log" aria-label="Registros de la partida">
            <div className="log-head">
                <h3>Registros</h3>
                <span className="chip tabular">{from}–{to - 1} / {steps.length}</span>
            </div>
            <ol className="log-list" style={{ '--log-rows': PAGE_SIZE }}>
                {positions.map((position) => (
                    <Row
                        key={position}
                        step={position === 0 ? null : steps[position - 1]}
                        position={position}
                        current={index === position}
                        onSeek={onSeek}
                    />
                ))}
            </ol>
            {pages > 1 && (
                <div className="log-pager" role="group" aria-label="Página de registros">
                    <button
                        type="button"
                        className="ghost"
                        disabled={page === 0}
                        onClick={() => goPage(page - 1)}
                        aria-label="Página anterior"
                        title="Página anterior"
                    >
                        <Icon name="chevron-left" />
                    </button>
                    <button type="button" className="ghost" disabled={page === followed} onClick={() => goPage(followed)}>
                        <Icon name="target" size={12} />
                        Ir al actual
                    </button>
                    <button
                        type="button"
                        className="ghost"
                        disabled={page === pages - 1}
                        onClick={() => goPage(page + 1)}
                        aria-label="Página siguiente"
                        title="Página siguiente"
                    >
                        <Icon name="chevron-right" />
                    </button>
                </div>
            )}
        </section>
    );
};

export default ReplayLog;