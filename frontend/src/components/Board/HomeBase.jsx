// frontend/src/components/Board/HomeBase.jsx
import { COLORS } from '../../constants/gameConstants';
import { NEST_HOLE, NEST_PAD, NEST_SPOTS } from '../../utils/boardGeometry';

const OUTER_RADIUS = 24;
const INNER_RADIUS = 20;

/** Nido de un jugador: cuadro de su color, cuadro interior más oscuro y los cuatro huecos de las fichas. */
const HomeBase = ({ nest, color }) => (
    <g>
        <rect
            x={nest.x}
            y={nest.y}
            width={nest.size}
            height={nest.size}
            rx={OUTER_RADIUS}
            fill={color}
            stroke={COLORS.stroke}
            strokeWidth="2"
        />
        <rect
            x={nest.x + NEST_PAD}
            y={nest.y + NEST_PAD}
            width={nest.size - 2 * NEST_PAD}
            height={nest.size - 2 * NEST_PAD}
            rx={INNER_RADIUS}
            fill="#000"
            fillOpacity={0.12}
        />
        {NEST_SPOTS.map((spot, i) => (
            <circle key={i} cx={nest.x + spot.x} cy={nest.y + spot.y} r={NEST_HOLE} fill="#000" fillOpacity={0.24} />
        ))}
    </g>
);

export default HomeBase;