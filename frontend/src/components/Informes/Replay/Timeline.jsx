// frontend/src/components/Informes/Replay/Timeline.jsx
import { useId, useMemo } from 'react';
import Icon from '../../Icon/Icon';
import { hour } from '../../../utils/informes';
import { MARKS, markOf } from './replay';

// Coordenadas del viewBox; se estira al ancho real
const TL_W = 1000;
const TL_H = 64;
const TL_PAD = 4;

const xAt = (i, last) => (last ? (i / last) * TL_W : 0);
const yAt = (p) => TL_PAD + (1 - p) * (TL_H - 2 * TL_PAD);
const MID = yAt(0.5);

/**
 * Línea de tiempo: tu P(ganar) a lo largo de toda la partida (área en tu
 * color por encima del 50% y en la del rival por debajo) y un cursor.
 * Bajo la curva va un carril con las marcas (captura, meta, 3er doble):
 * cada una con su icono y su color, así no se confunden. Encima de la curva hay
 * un range nativo invisible: arrastrar, tocar y teclado funcionan solos.
 * La curva y las marcas solo dependen de la partida: se calculan una vez;
 * en cada paso solo se mueve el cursor.
 */
const Timeline = ({ steps, series, index, onSeek }) => {
    const clip = useId().replace(/[^a-zA-Z0-9_-]/g, '');
    const last = steps.length;

    const curve = useMemo(() => {
        const line = series.map((p, i) => `${xAt(i, last)},${yAt(p)}`).join(' ');
        const area = `${xAt(0, last)},${MID} ${line} ${xAt(last, last)},${MID}`;
        return { line, area };
    }, [series, last]);

    const marks = useMemo(() => steps.flatMap((step, i) => {
        const kind = markOf(step);
        if (!kind) return [];
        return [(
            <span
                key={step.numero}
                className={`tl-mark ${kind}`}
                style={{ left: `${((i + 1) / steps.length) * 100}%` }}
                title={`#${step.numero} · ${MARKS[kind].label}`}
            >
                <Icon name={MARKS[kind].icon} size={12} />
            </span>
        )];
    }), [steps]);

    const current = index > 0 ? steps[index - 1] : null;
    const cursor = xAt(index, last);

    return (
        <section className="panel replay-timeline" aria-label="Línea de tiempo de la partida">
            <div className="tl-head">
                <span className="label">Línea de tiempo · tu P(ganar)</span>
                <span className="tl-legend" aria-hidden="true">
                    {Object.entries(MARKS).map(([kind, mark]) => (
                        <span key={kind} className={`tl-key ${kind}`}>
                            <Icon name={mark.icon} size={12} />
                            {mark.label}
                        </span>
                    ))}
                </span>
            </div>
            <div className="tl-track">
                <svg className="tl-svg" viewBox={`0 0 ${TL_W} ${TL_H}`} preserveAspectRatio="none" aria-hidden="true">
                    <defs>
                        <clipPath id={`${clip}-up`}><rect x="0" y="0" width={TL_W} height={MID} /></clipPath>
                        <clipPath id={`${clip}-down`}><rect x="0" y={MID} width={TL_W} height={TL_H - MID} /></clipPath>
                    </defs>
                    <polygon className="tl-area mine" points={curve.area} clipPath={`url(#${clip}-up)`} />
                    <polygon className="tl-area rival" points={curve.area} clipPath={`url(#${clip}-down)`} />
                    <line className="tl-mid" x1="0" x2={TL_W} y1={MID} y2={MID} />
                    <polyline className="tl-line" points={curve.line} />
                    <line className="tl-cursor" x1={cursor} x2={cursor} y1="0" y2={TL_H} />
                </svg>
                <input
                    type="range"
                    className="tl-input"
                    min={0}
                    max={last}
                    value={index}
                    onChange={(e) => onSeek(Number(e.target.value))}
                    aria-label="Paso de la partida"
                    aria-valuetext={`Paso ${index} de ${last}`}
                />
            </div>
            <div className="tl-marks" aria-hidden="true">{marks}</div>
            <div className="tl-foot">
                <span>Paso {index} de {last}</span>
                <span>{current ? hour(current.hora) : 'inicio'}</span>
            </div>
        </section>
    );
};

export default Timeline;