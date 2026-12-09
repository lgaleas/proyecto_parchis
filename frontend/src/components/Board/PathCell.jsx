// frontend/src/components/Board/PathCell.jsx
import { COLORS, SAFE_CELLS } from '../../constants/gameConstants';
import { cellCenter, cellPolygon } from '../../utils/boardGeometry';

// Estrella de 5 puntas centrada en (0, 0), radio exterior 10 e interior 4
const STAR_POINTS = '0,-10 2.35,-3.24 9.51,-3.09 3.8,1.24 5.88,8.09 0,4 -5.88,8.09 -3.8,1.24 -9.51,-3.09 -2.35,-3.24';

/**
 * Casilla del camino principal con bordes negros nítidos.
 * Las casillas seguras dibujan su estrella (SVG, no texto) en el centro geométrico.
 */
const PathCell = ({ num, exitColor = null }) => {
    const safe = SAFE_CELLS.includes(num);
    const star = safe && !exitColor ? cellCenter(num) : null;

    return (
        <g>
            <polygon
                points={cellPolygon(num)}
                fill={exitColor ?? (safe ? COLORS.safe : COLORS.pathCell)}
                stroke={COLORS.pathStroke}
                strokeWidth="2"
                strokeLinejoin="round"
            />
            {star && (
                <polygon
                    points={STAR_POINTS}
                    transform={`translate(${star.x} ${star.y})`}
                    fill={COLORS.star}
                    opacity={0.72}
                    pointerEvents="none"
                />
            )}
        </g>
    );
};

export default PathCell;