// frontend/src/components/Thinking/Thinking.jsx
import Icon from '../Icon/Icon';
import { rollLabel } from '../../utils/texts';

/**
 * Aviso mientras la IA calcula el plan de TU tirada. Muestra los dados
 * registrados y deja corregirlos al instante: el cálculo se corta solo.
 */
const Thinking = ({ roll, disabled, onCorrect }) => (
    <section className="panel thinking" role="status" aria-live="polite">
        <h3><Icon name="loader" spin />La IA está pensando</h3>
        {roll && <p className="prompt">Registrado: <b className="tabular">{rollLabel(roll)}</b></p>}
        <button disabled={disabled} onClick={onCorrect}>
            <Icon name="pencil" />
            <span>Corregir dados</span>
            <kbd>⌫</kbd>
        </button>
    </section>
);

export default Thinking;