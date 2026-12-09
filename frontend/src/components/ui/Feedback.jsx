// frontend/src/components/ui/Feedback.jsx
import Icon from '../Icon/Icon';

const TONE_ICON = { danger: 'alert', warning: 'alert', info: 'info', success: 'check-circle' };

/**
 * Aviso en bloque con icono por tono. `tone` = '' (advertencia) | 'danger' | 'info' | 'success'.
 * `icon` fuerza otro icono; `role` p. ej. 'alert' para errores que deben anunciarse.
 */
export const Notice = ({ tone = '', icon, role, children }) => (
    <p className={`notice${tone ? ` ${tone}` : ''}`} role={role}>
        <Icon name={icon ?? TONE_ICON[tone] ?? 'alert'} />
        <span>{children}</span>
    </p>
);

/** Estado de carga: icono girando + texto. */
export const Loading = ({ children = 'Cargando…' }) => (
    <p className="hint loading" aria-live="polite">
        <Icon name="loader" spin />
        <span>{children}</span>
    </p>
);