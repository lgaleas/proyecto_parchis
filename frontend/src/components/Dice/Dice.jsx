// frontend/src/components/Dice/Dice.jsx
import { DICE_SIZE } from '../../constants/gameConstants';

const INSET = 4;
const RADIUS = 12;
const VALUE_SIZE = 40;

/**
 * Dado con el número grande (se lee de un vistazo). Se dibuja a su tamaño
 * real (`size`); el color del borde sale del asiento (`seat`) vía CSS.
 * Atenuado si ya se usó. `mark` = 'typing' (dado que acabas de teclear)
 * o 'verdict' (tirada que conviene rotar).
 */
const Dice = ({ value, seat, used = false, mark = null, size = DICE_SIZE }) => (
    <svg
        className={`die${used ? ' used' : ''}${mark ? ` ${mark}` : ''}`}
        width={size}
        height={size}
        viewBox={`0 0 ${DICE_SIZE} ${DICE_SIZE}`}
        aria-label={`dado ${value}${used ? ' (usado)' : ''}`}
    >
        <rect
            className={`die-frame ${seat}`}
            x={INSET}
            y={INSET}
            width={DICE_SIZE - 2 * INSET}
            height={DICE_SIZE - 2 * INSET}
            rx={RADIUS}
        />
        <text
            className="die-value"
            x={DICE_SIZE / 2}
            y={DICE_SIZE / 2}
            textAnchor="middle"
            dominantBaseline="central"
            fontSize={VALUE_SIZE}
        >
            {value}
        </text>
    </svg>
);

export default Dice;