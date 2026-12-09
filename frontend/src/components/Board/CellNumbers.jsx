// frontend/src/components/Board/CellNumbers.jsx

import { COLORS, SAFE_CELLS } from '../../constants/gameConstants';
import { MAIN_PATH } from '../../constants/boardPaths';
import { numberPoint } from '../../utils/boardGeometry';

// Casillas de salida principales (por ejemplo, 1 y 35) y casillas seguras
const HIDDEN_NUMBERS = new Set(SAFE_CELLS);

/**
 * Números de casilla, omitiendo las casillas de salida y casillas seguras
 * según lo solicitado.
 */
const CellNumbers = () => (
    <g
        pointerEvents="none"
        fontSize="12"
        fontWeight="bold"
        fontFamily="Arial, sans-serif"
        fill={COLORS.text}
        stroke="#fff"
        strokeWidth="4"
        strokeLinejoin="round"
        paintOrder="stroke"
        textAnchor="middle"
        dominantBaseline="central"
    >
        {MAIN_PATH.filter(({ num }) => !HIDDEN_NUMBERS.has(num)).map(({ num }) => {
            const { x, y } = numberPoint(num);
            return <text key={num} x={x} y={y}>{num}</text>;
        })}
    </g>
);

export default CellNumbers;