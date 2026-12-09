// frontend/src/components/KeyboardStatus/KeyboardStatus.jsx
import Icon from '../Icon/Icon';

// modo -> [tono, icono, texto]. Siempre visible y de tamaño fijo: solo cambia de color.
const MODES = {
    ready: ['success', 'check-circle', 'Teclado listo'],
    typing: ['info', 'pencil', 'Escribiendo'],
    away: ['warning', 'alert', 'Haz clic aquí'],
};

/** Estado del teclado: verde = recibe teclas, azul = escribes en un campo, ámbar = sin foco. */
const KeyboardStatus = ({ mode }) => {
    const [tone, icon, text] = MODES[mode] ?? MODES.away;

    return (
        <div className={`key-status ${tone}`} role="status" aria-live="polite">
            <Icon name={icon} size={20} />
            <span className="key-status-text">{text}</span>
        </div>
    );
};

export default KeyboardStatus;