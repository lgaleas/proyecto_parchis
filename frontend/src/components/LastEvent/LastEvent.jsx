// frontend/src/components/LastEvent/LastEvent.jsx
import Dice from '../Dice/Dice';
import Icon from '../Icon/Icon';
import { describeEntry, describeEvent, extraEvents } from '../../utils/texts';

// evento del motor -> [icono, tono del chip, etiqueta corta]. El detalle completo va en el tooltip.
const EVENT_CHIPS = {
    CAPTURA: ['swords', 'danger', 'Captura'],
    CAPTURA_SALIDA: ['swords', 'danger', 'Captura en salida'],
    META: ['star', 'success', 'Meta'],
    TRIPLE_DOBLE: ['alert', 'danger', '3er doble'],
    CASTIGO: ['arrow-down', 'danger', 'Vuelve a casa'],
    BONO_PERDIDO: ['x', 'warning', 'Bono perdido'],
    MOVER: ['arrow-right', 'info', 'Avance forzado'],
    SACAR: ['piece', 'info', 'Sale de casa'],
};

const EventChip = ({ event }) => {
    const [kind] = event.split(':');
    const [icon, tone, label] = EVENT_CHIPS[kind] ?? ['info', '', kind];
    return (
        <span className={`chip ${tone}`} title={describeEvent(event)}>
            <Icon name={icon} size={12} />
            {label}
        </span>
    );
};

/** Lo último que pasó en la mesa: dados reales en una tirada, una línea en una jugada y chips con icono por evento. */
const LastEvent = ({ entry }) => {
    if (!entry) {
        return (
            <section className="panel last-event empty" aria-label="Último movimiento">
                <Icon name="dice" size={24} />
            </section>
        );
    }

    const seat = entry.esMio ? 'mine' : 'rival';
    const events = extraEvents(entry);

    return (
        <section className={`panel last-event ${seat}`} aria-label="Último movimiento" aria-live="polite">
            <div className="last-event-head">
                <span className="label">Último movimiento</span>
                <span className="chip">
                    <span className="dot" aria-hidden="true" />
                    {entry.esMio ? 'Tú' : 'Rival'}
                </span>
            </div>

            {entry.tipo === 'tirada' ? (
                <div className="last-event-dice">
                    {entry.dados.map((value, i) => <Dice key={i} value={value} seat={seat} size={40} />)}
                    {entry.rotadas > 0 && (
                        <span className="chip accent"><Icon name="gem" size={12} />{entry.rotadas}</span>
                    )}
                </div>
            ) : (
                <p className="last-event-text">{describeEntry(entry)}</p>
            )}

            {events.length > 0 && (
                <div className="chip-row">
                    {events.map((event, i) => <EventChip key={i} event={event} />)}
                </div>
            )}
        </section>
    );
};

export default LastEvent;