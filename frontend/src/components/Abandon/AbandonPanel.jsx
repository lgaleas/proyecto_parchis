// frontend/src/components/Abandon/AbandonPanel.jsx
import Icon from '../Icon/Icon';
import { MY_SEAT, RIVAL_SEAT } from '../../constants/gameConstants';

/**
 * Alguien salió de la mesa: la partida termina y gana quien se quedó
 * (POST /partidas/{id}/abandonar). ← lo deshace.
 */
const AbandonPanel = ({ disabled, onAbandon, onCancel }) => (
    <section className="panel">
        <h3><Icon name="flag" size={20} />Alguien salió de la mesa</h3>
        <div className="actions-row">
            <button className="primary" disabled={disabled} onClick={() => onAbandon(MY_SEAT)}>Se fue el rival</button>
            <button disabled={disabled} onClick={() => onAbandon(RIVAL_SEAT)}>Me fui yo</button>
        </div>
        <button className="ghost" disabled={disabled} onClick={onCancel}>Cancelar <kbd>Esc</kbd></button>
    </section>
);

export default AbandonPanel;