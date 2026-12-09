// frontend/src/components/Board/CenterPiece.jsx
import { COLORS } from '../../constants/gameConstants';
import { INNER_RECT } from '../../utils/boardGeometry';

/**
 * Cuadrado interior del cruce: cuatro triángulos de meta con bordes negros.
 */
const CenterPiece = ({ palette }) => {
    const { x, y, w } = INNER_RECT;
    const x2 = x + w;
    const y2 = y + w;
    const mx = x + w / 2;
    const my = y + w / 2;

    return (
        <g stroke={COLORS.pathStroke} strokeWidth="2" strokeLinejoin="round">
            <polygon points={`${x},${y} ${x2},${y} ${mx},${my}`} fill={palette.topLeft} />
            <polygon points={`${x2},${y} ${x2},${y2} ${mx},${my}`} fill={palette.rival} />
            <polygon points={`${x2},${y2} ${x},${y2} ${mx},${my}`} fill={palette.bottomRight} />
            <polygon points={`${x},${y2} ${x},${y} ${mx},${my}`} fill={palette.mine} />
        </g>
    );
};

export default CenterPiece;