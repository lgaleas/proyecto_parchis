// frontend/src/components/Informes/Dados/cells.jsx
import Icon from '../../Icon/Icon';
import { pct, signedZ } from '../../../utils/informes';

/** Cifra con icono de alerta cuando se sale de lo esperable con dados justos. */
export const Alerted = ({ alert, children }) => (
    <span className={alert ? 'cell-alert' : undefined}>
        {children}
        {alert && <Icon name="alert" size={12} />}
    </span>
);

/** Frecuencia observada de un evento de dados y su z. */
export const EventCell = ({ event }) => (
    <Alerted alert={event.alerta}>
        {pct(event.porcentaje)} <span className="muted">z {signedZ(event.z)}</span>
    </Alerted>
);