// frontend/src/components/DiceGuide/DiceGuide.jsx
import { useState } from 'react';
import './DiceGuide.css';
import Icon from '../Icon/Icon';
import { percent } from '../../utils/texts';
import {
    DOUBLES_WARNING,
    FACES,
    diceKey,
    isRotate,
    points,
    summarizeGuideRule,
    toneClassOf,
} from '../../utils/dice';

const KeepBadge = ({ children }) => (
    <span className="guide-badge keep"><Icon name="check" /> {children}</span>
);

const RotateBadge = ({ children }) => (
    <span className="guide-badge rotate"><Icon name="rotate" /> {children}</span>
);

/**
 * Regla visual inequívoca:
 * - El bloque ROJO (icono de rotación) SIEMPRE indica qué debes descartar con gema.
 * - El bloque VERDE (icono de check) SIEMPRE indica qué debes conservar.
 * Así el usuario jamás confunde una lista de "quédate" con una de "rota".
 */
const TacticalRule = ({ summary, thresholdPts }) => {
    const { rotateCount, keepCount, rotatePct, action, items } = summary;

    if (rotateCount === 0) {
        return (
            <div className="guide-banner keep-all">
                <div className="guide-banner-head">
                    <KeepBadge>No gastes gema</KeepBadge>
                    <span className="guide-ratio tabular">0/21 pares</span>
                </div>
                <p className="guide-banner-sub">
                    Quédate con cualquier tirada (ninguna pierde ≥ {thresholdPts} pts).
                </p>
            </div>
        );
    }

    if (action === 'quedarse') {
        return (
            <div className="guide-split">
                <div className="guide-banner keep-only">
                    <div className="guide-banner-head">
                        <KeepBadge>Solo quédate si sale</KeepBadge>
                        <span className="guide-ratio tabular">{keepCount}/21 pares</span>
                    </div>
                    <div className="guide-pills">
                        {items.map((text, i) => (
                            <span key={i} className="guide-pill keep">{text}</span>
                        ))}
                    </div>
                </div>
                <div className="guide-banner rotate-rest">
                    <div className="guide-banner-head">
                        <RotateBadge>Rota cualquier otra tirada</RotateBadge>
                        <span className="guide-ratio tabular">{rotateCount} pares ({rotatePct}%)</span>
                    </div>
                </div>
            </div>
        );
    }

    return (
        <div className="guide-split">
            <div className="guide-banner rotate-only">
                <div className="guide-banner-head">
                    <RotateBadge>Rota con gema si sale</RotateBadge>
                    <span className="guide-ratio tabular">{rotateCount}/21 pares ({rotatePct}%)</span>
                </div>
                <div className="guide-pills">
                    {items.map((text, i) => (
                        <span key={i} className="guide-pill rotate">{text}</span>
                    ))}
                </div>
            </div>
            <div className="guide-keep-note">
                <Icon name="check" />
                <span>Quédate con el resto de combinaciones</span>
            </div>
        </div>
    );
};

const Grid = ({ rolls, margin, checking }) => {
    const activeKey = checking ? diceKey(...checking) : null;
    return (
        <div className="guide-matrix-wrap">
            <table className="guide-grid">
                <thead>
                    <tr>
                        <th scope="col" aria-label="dado 1 \ dado 2">D1\2</th>
                        {FACES.map((f) => <th key={f} scope="col">{f}</th>)}
                    </tr>
                </thead>
                <tbody>
                    {FACES.map((a) => (
                        <tr key={a}>
                            <th scope="row">{a}</th>
                            {FACES.map((b) => {
                                const key = diceKey(a, b);
                                const roll = rolls.get(key);
                                const tone = toneClassOf(roll.diferencia);
                                const mustRotate = isRotate(roll, margin);
                                const isCurrent = key === activeKey;
                                return (
                                    <td
                                        key={b}
                                        className={`${tone}${mustRotate ? ' rotate' : ''}${isCurrent ? ' current' : ''}`}
                                        title={`${a}-${b}: ${points(roll.diferencia, 1)} pts (${percent(roll.probabilidad)} de ganar)${mustRotate ? ' · ROTAR' : ''}`}
                                    >
                                        {points(roll.diferencia)}
                                    </td>
                                );
                            })}
                        </tr>
                    ))}
                </tbody>
            </table>
            <div className="guide-legend">
                <span className="chip success"><Icon name="arrow-up" size={12} />gana pts</span>
                <span className="chip danger"><Icon name="rotate" size={12} />borde rojo = rotar</span>
            </div>
        </div>
    );
};

const DiceGuide = ({ guide, left, margin, checking = null }) => {
    const [view, setView] = useState('rule');
    const rolls = new Map(guide.tiradas.map((r) => [diceKey(...r.dados), r]));
    const summary = summarizeGuideRule(guide, margin);
    const thresholdPts = Number((margin * 100).toFixed(1));
    const gemGain = guide.mediaConRotadas - guide.media;

    return (
        <section className="panel dice-guide">
            <div className="guide-head">
                <div className="guide-title-wrap">
                    <Icon name="target" size={20} />
                    <h3>Guía de rotación</h3>
                    <span className="chip accent tabular"><Icon name="gem" />{left}</span>
                </div>
                <div className="guide-tabs" role="tablist" aria-label="Vista de guía de dados">
                    <button
                        type="button"
                        role="tab"
                        aria-selected={view === 'rule'}
                        className={view === 'rule' ? 'active' : undefined}
                        onClick={() => setView('rule')}
                    >
                        Regla
                    </button>
                    <button
                        type="button"
                        role="tab"
                        aria-selected={view === 'matrix'}
                        className={view === 'matrix' ? 'active' : undefined}
                        onClick={() => setView('matrix')}
                    >
                        Matriz 36
                    </button>
                </div>
            </div>

            {view === 'rule' ? (
                <>
                    <div className="guide-metrics">
                        <div className="guide-metric">
                            <span className="label">Media</span>
                            <span className="guide-metric-val num-right">{percent(guide.media, 1)}</span>
                        </div>
                        <div className="guide-metric">
                            <span className="label">Con gema</span>
                            <span className="guide-metric-val num-right">
                                {percent(guide.mediaConRotadas, 1)}
                                {gemGain >= 0.001 && <small className="gem-boost"> {points(gemGain, 1)}</small>}
                            </span>
                        </div>
                        <div className="guide-metric">
                            <span className="label">Umbral</span>
                            <span className="guide-metric-val num-right">−{thresholdPts} pts</span>
                        </div>
                    </div>

                    <TacticalRule summary={summary} thresholdPts={thresholdPts} />

                    {guide.evitarDobles && (
                        <p className="guide-warning">
                            <span className="chip warning"><Icon name="alert" />Dobles</span>
                            <span>{DOUBLES_WARNING[guide.evitarDobles]}</span>
                        </p>
                    )}
                </>
            ) : (
                <Grid rolls={rolls} margin={margin} checking={checking} />
            )}
        </section>
    );
};

export default DiceGuide;