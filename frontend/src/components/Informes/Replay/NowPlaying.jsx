// frontend/src/components/Informes/Replay/NowPlaying.jsx
import Icon from '../../Icon/Icon';
import { MIN_DELTA } from '../../../utils/dice';
import { describeEntry, describeEvent, extraEvents, percent } from '../../../utils/texts';
import { hour, pts } from '../../../utils/informes';

/** ¿Siguió tu jugada a la IA? Solo en tus jugadas registradas con la IA activa. */
const AiNote = ({ step }) => {
    if (step.tipo !== 'jugada' || !step.esMio || step.siguioIA == null) return null;
    if (step.siguioIA) return <span className="chip success"><Icon name="star" size={12} />Como la IA</span>;
    const known = step.iaProbabilidad != null && step.iaMejorProbabilidad != null;
    const lost = known ? step.iaProbabilidad - step.iaMejorProbabilidad : 0;
    return <span className="chip warning">Distinta a la IA{lost < 0 ? ` · ${pts(lost)} pts` : ''}</span>;
};

/** P(ganar) tras el paso y cuánto cambió respecto al anterior. */
const StepMeter = ({ value, delta }) => {
    if (value == null) return null;
    let tone = null;
    if (delta >= MIN_DELTA) tone = 'success';
    else if (delta <= -MIN_DELTA) tone = 'danger';
    return (
        <span className="deck-meter">
            <b className="tabular">{percent(value, 1)}</b>
            {tone && (
                <span className={`chip ${tone}`}>
                    <Icon name={delta > 0 ? 'arrow-up' : 'arrow-down'} size={12} />
                    {(Math.abs(delta) * 100).toFixed(1)}
                </span>
            )}
        </span>
    );
};

/** Lo que pasó en el paso actual: texto, eventos y notas. Se anuncia a los lectores de pantalla. */
const NowPlaying = ({ step, starter, value, delta }) => {
    const events = step ? extraEvents(step) : [];
    return (
        <div className="deck-now" aria-live="polite">
            <div className="deck-head">
                <span className="label">{step ? `#${step.numero} · ${hour(step.hora)}` : 'Inicio'}</span>
                <StepMeter value={value} delta={delta} />
            </div>
            <p className="deck-text">{step ? describeEntry(step) : `Empieza ${starter}.`}</p>
            {step && (step.rotadas > 0 || step.tipo === 'jugada') && (
                <div className="deck-tags">
                    {step.rotadas > 0 && <span className="chip accent"><Icon name="gem" size={12} />{step.rotadas}</span>}
                    <AiNote step={step} />
                    {step.tipo === 'jugada' && step.opciones > 1 && (
                        <span className="chip">{step.opciones} jugadas posibles</span>
                    )}
                </div>
            )}
            {events.length > 0 && (
                <ul className="deck-events">
                    {events.map((event, i) => <li key={i}>{describeEvent(event)}</li>)}
                </ul>
            )}
        </div>
    );
};

export default NowPlaying;