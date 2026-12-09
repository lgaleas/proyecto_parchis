// frontend/src/components/Board/CellPicker.jsx
import { MAIN_PATH, RED_HOME_RUN, YELLOW_HOME_RUN } from '../../constants/boardPaths';
import { cellPolygon } from '../../utils/boardGeometry';

// Pasillo de cada prefijo de ficha tal como se dibuja: R = el tuyo, Y = el del rival (meta incluida)
const HOME_RUNS = { R: RED_HOME_RUN, Y: YELLOW_HOME_RUN };
const NEST_RADIUS = 24;

const Cell = ({ position, onPick }) => (
    <polygon points={cellPolygon(position)} onClick={() => onPick(position)} />
);

/**
 * Casillas tocables para colocar una ficha en el modo "ajustar": todo el
 * camino, el pasillo de su color (con la meta) y su nido (tocarlo =
 * mandarla a casa). Va por encima de las fichas.
 */
const CellPicker = ({ prefix, nest, onPick }) => (
    <g className="cell-picker">
        <rect x={nest.x} y={nest.y} width={nest.size} height={nest.size} rx={NEST_RADIUS} onClick={() => onPick('home')} />
        {MAIN_PATH.map((c) => <Cell key={c.num} position={c.num} onPick={onPick} />)}
        {HOME_RUNS[prefix].map((c) => <Cell key={c.id} position={c.id} onPick={onPick} />)}
    </g>
);

export default CellPicker;