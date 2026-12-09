// frontend/src/components/Board/HomeRunCell.jsx
import { COLORS } from '../../constants/gameConstants';
import { cellPolygon } from '../../utils/boardGeometry';

/** Casilla del pasillo final con líneas divisorias negras. */
const HomeRunCell = ({ id, color }) => (
    <polygon
        points={cellPolygon(id)}
        fill={color}
        stroke={COLORS.pathStroke}
        strokeWidth="2"
        strokeLinejoin="round"
    />
);

export default HomeRunCell;