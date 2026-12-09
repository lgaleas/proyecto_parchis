// frontend/src/components/OptionsPanel/OptionsPanel.jsx
import Icon from '../Icon/Icon';
import { percent, place, stepsLabel } from '../../utils/texts';
import { MIN_DELTA, points } from '../../utils/dice';

const Move = ({ o }) => (
    <span className="move">
        <span>{place(o.origen)}</span>
        <span className="move-arrow" aria-hidden="true"><Icon name="arrow-right" size={12} /></span>
        <b>{place(o.destino)}</b>
        <span className="chip">{stepsLabel(o)}</span>
        {o.captura && <span className="chip danger"><Icon name="swords" size={12} />come</span>}
    </span>
);

const Prob = ({ o }) => (o.probabilidad == null ? <span className="muted">—</span> : (
    <span
        className={`prob${o.aproximada ? ' rough' : ''}`}
        title={o.aproximada ? 'Valorada a una sola tirada: menos precisa que la recomendada' : undefined}
    >
        {o.aproximada && '≈'}{percent(o.probabilidad)}
    </span>
));

const Delta = ({ o, bestProb }) => {
    if (o.probabilidad == null || bestProb == null) return <span className="muted">—</span>;
    const diff = o.probabilidad - bestProb;
    if (Math.abs(diff) < MIN_DELTA) return <span className="delta-zero">0.0</span>;
    return <span className={diff < 0 ? 'delta-neg' : 'delta-zero'}>{points(diff, 1)}</span>;
};

const OptionsPanel = ({
    decision, options, plan, recommendedIndex, highlightedIndex, disabled, onFollow, onPlay, onHover,
}) => {
    const title = decision.tipo === 'bonus' ? `Bono de ${decision.bono}: mueve` : 'Plan recomendado';
    const planValue = plan[0]?.probabilidad;
    const bestProb = options[0]?.probabilidad ?? planValue ?? null;

    return (
        <section className="panel">
            {plan.length > 0 ? (
                <div className="advice">
                    <div className="advice-title">
                        <span>{title}</span>
                        <div>
                            {planValue != null && <span className="chip tabular">{percent(planValue)}</span>}
                            {decision.obligado && <span className="chip">rompe bloqueo</span>}
                        </div>
                    </div>
                    <ol className="plan">
                        {plan.map((o, i) => (
                            <li key={i}>
                                {plan.length > 1 && <span className="step-num">{i + 1}</span>}
                                <Move o={o} />
                            </li>
                        ))}
                    </ol>
                    <button className="primary done" disabled={disabled} onClick={onFollow}>
                        <Icon name="check" />
                        Hecho <kbd>Enter</kbd>
                    </button>
                </div>
            ) : (
                <>
                    <h3>Tu jugada</h3>
                    <p className="hint">No hay modelo cargado: elige tú la jugada.</p>
                </>
            )}

            <details className="alternatives" open={plan.length === 0}>
                <summary>Comparar jugadas posibles ({options.length})</summary>
                <table className="data-table options-table">
                    <thead>
                        <tr>
                            <th scope="col">#</th>
                            <th scope="col">Jugada</th>
                            <th scope="col" className="num">Δ pts</th>
                            <th scope="col" className="num">P(ganar)</th>
                        </tr>
                    </thead>
                    <tbody>
                        {options.map((o, i) => {
                            const isReco = o.indice === recommendedIndex;
                            const isActive = o.indice === highlightedIndex;
                            const rowClass = `${isActive ? 'active ' : ''}${isReco ? 'recommended' : ''}`.trim();
                            return (
                                <tr
                                    key={o.indice}
                                    className={rowClass || undefined}
                                    onClick={() => !disabled && onPlay(o.indice)}
                                    onMouseEnter={() => onHover(o.indice)}
                                    onMouseLeave={() => onHover(null)}
                                >
                                    <td>{i < 9 ? <kbd>{i + 1}</kbd> : <span className="muted">·</span>}</td>
                                    <td>
                                        <Move o={o} />
                                        {isReco && <> <span className="chip accent"><Icon name="star" size={12} />IA</span></>}
                                    </td>
                                    <td className="num">
                                        <Delta o={o} bestProb={bestProb} />
                                    </td>
                                    <td className="num">
                                        <Prob o={o} />
                                    </td>
                                </tr>
                            );
                        })}
                    </tbody>
                </table>
            </details>
        </section>
    );
};

export default OptionsPanel;