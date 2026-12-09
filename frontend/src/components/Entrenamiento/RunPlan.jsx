// frontend/src/components/Entrenamiento/RunPlan.jsx
import Icon from '../Icon/Icon';
import { Card, Gauge } from '../Informes/charts';
import { pct } from '../../utils/informes';
import { durationText } from '../../utils/tiempo';
import { buildRunPlan } from '../../utils/entrenamiento';

/** Verde si el límite inferior supera el 50%, rojo si el superior no llega, gris si no hay diferencia. */
const edgeTone = (value, margin) => {
    if (value - margin > 0.5) return 'good';
    return value + margin < 0.5 ? 'bad' : '';
};

const Versus = ({ label, value, margin }) => (
    <>
        <span className="muted">{label}</span>
        <Gauge value={value} tone={edgeTone(value, margin)}>{pct(value, 0)}</Gauge>
    </>
);

/** Evaluaciones de la corrida en un solo lugar: hechas, en curso y pendientes, con su resultado. */
const RunPlan = ({ status }) => {
    const plan = buildRunPlan(status);
    if (!plan) return null;
    const { items, final, finalChip, finalState, remainingToNext, rate } = plan;

    return (
        <Card wide title="Evaluaciones" hint="Verde = supera al rival con margen. La prueba final decide si se publica.">
            <ol className="plan-list">
                {items.map(({ number, at, row, state }) => (
                    <li key={at} className={`plan-item ${state}`}>
                        <span className="plan-dot" aria-hidden="true" />
                        <span className="plan-name">Evaluación #{number}</span>
                        <span className="plan-at tabular">{at.toLocaleString('es-EC')} partidas</span>
                        <span className="plan-result">
                            {row && (
                                <>
                                    <Versus label="Campeón" value={row.vs_campeon} margin={row.margen_campeon} />
                                    <Versus label="Heurística" value={row.vs_heuristica} margin={row.margen_heuristica} />
                                    {row.promovido && <span className="chip accent"><Icon name="star" size={12} />Nuevo campeón</span>}
                                </>
                            )}
                            {state === 'current' && <span className="chip warning">En curso</span>}
                        </span>
                    </li>
                ))}
                <li className={`plan-item ${finalState}`}>
                    <span className="plan-dot" aria-hidden="true" />
                    <span className="plan-name">Prueba final</span>
                    <span className="plan-at">semillas reservadas</span>
                    <span className="plan-result">
                        {final && (
                            <>
                                <Versus label="Red de partida" value={final.vs_campeon} margin={final.margen_campeon} />
                                <Versus label="Heurística" value={final.vs_heuristica} margin={final.margen_heuristica} />
                                <span className={`chip ${finalChip[0]}`}><Icon name={finalChip[2]} size={12} />{finalChip[1]}</span>
                            </>
                        )}
                        {finalState === 'current' && <span className="chip warning">En curso</span>}
                    </span>
                </li>
            </ol>
            {remainingToNext != null && (
                <div className="chip-row">
                    <span className="chip">
                        <Icon name="clock" size={12} />
                        Próxima en {remainingToNext.toLocaleString('es-EC')} partidas
                        {rate ? ` · ~${durationText(remainingToNext / rate)}` : ''}
                    </span>
                </div>
            )}
        </Card>
    );
};

export default RunPlan;