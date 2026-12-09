// frontend/src/components/Adjust/AdjustPanel.jsx
import Icon from '../Icon/Icon';
import { MY_SEAT, RIVAL_SEAT } from '../../constants/gameConstants';
import { isMine } from '../../utils/texts';

const TURNS = [[MY_SEAT, 'Tú'], [RIVAL_SEAT, 'Rival']];

/**
 * Modo "ajustar tablero" (azul = edición manual): toca una ficha y luego
 * su casilla (su nido = a casa). Se guarda como un registro más: ← lo deshace.
 */
const AdjustPanel = ({ draft, selected, moved, disabled, onTurn, onSave, onCancel }) => (
    <section className="panel adjust">
        <h3><Icon name="sliders" size={20} />Ajustar tablero</h3>
        <p className="prompt">
            {selected
                ? <>Toca la casilla de {isMine(selected) ? 'tu ficha' : 'la ficha rival'} (su nido = a casa).</>
                : 'Toca una ficha y luego su casilla.'}
        </p>
        <div className="field">
            <span className="label">Tira ahora</span>
            <div className="segmented" role="group" aria-label="Quién tira ahora">
                {TURNS.map(([seat, label]) => (
                    <button
                        key={seat}
                        className={draft.turn === seat ? 'active' : undefined}
                        aria-pressed={draft.turn === seat}
                        onClick={() => onTurn(seat)}
                    >
                        {label}
                    </button>
                ))}
            </div>
        </div>
        <div className="actions-row">
            <button className="primary" disabled={disabled} onClick={onSave}>
                <Icon name="check" />
                Guardar{moved > 0 && <span className="chip">{moved}</span>}
            </button>
            <button className="ghost" disabled={disabled} onClick={onCancel}>Cancelar <kbd>Esc</kbd></button>
        </div>
    </section>
);

export default AdjustPanel;