// frontend/src/components/Board/LastMoveTrail.jsx
import { cellCenter } from '../../utils/boardGeometry';
import { isMine } from '../../utils/texts';

const DOT_RADIUS = 4;
const GHOST_RADIUS = 12;
const END_RADIUS = 16;
const CAPTURE_RADIUS = 20;

const toPoint = (p) => `${p.x},${p.y}`;

/** Recorrido de UNA ficha en el registro: de su origen a donde acabó, pasando por cada casilla. */
const Segment = ({ segment }) => {
    const origin = cellCenter(segment.origen);
    if (!origin) return null;
    const centers = segment.camino.map(cellCenter).filter(Boolean);
    const end = centers.length ? centers[centers.length - 1] : origin;
    const line = [origin, ...centers].map(toPoint).join(' ');
    const side = isMine(segment.ficha) ? 'mine' : 'rival';

    return (
        <g className={`move-trail ${side}`}>
            {centers.length > 0 && (
                <>
                    <polyline className="trail-casing" points={line} />
                    <polyline className="trail-line" points={line} />
                </>
            )}
            {centers.slice(0, -1).map((p, i) => (
                <circle key={i} className="trail-dot" cx={p.x} cy={p.y} r={DOT_RADIUS} />
            ))}
            {!segment.salida && centers.length > 0 && (
                <circle className="trail-ghost" cx={origin.x} cy={origin.y} r={GHOST_RADIUS} />
            )}
            <circle className={`trail-end${segment.salida ? ' exit' : ''}`} cx={end.x} cy={end.y} r={END_RADIUS} />
        </g>
    );
};

/**
 * Estela de un registro de la repetición (ver utils/moves.stepTrail): un
 * trazo por ficha movida, completo aunque parte lo jugara el motor solo, y
 * un anillo rojo en cada casilla donde se comió. Va debajo de las fichas y
 * no se puede tocar. En la partida en vivo no se dibuja.
 */
const LastMoveTrail = ({ trail }) => {
    if (!trail) return null;
    return (
        <g className="move-trails" pointerEvents="none" aria-hidden="true">
            {trail.segments.map((segment) => <Segment key={segment.ficha} segment={segment} />)}
            {trail.captures.map((cell) => {
                const c = cellCenter(cell);
                return c && <circle key={`x-${cell}`} className="trail-capture" cx={c.x} cy={c.y} r={CAPTURE_RADIUS} />;
            })}
        </g>
    );
};

export default LastMoveTrail;