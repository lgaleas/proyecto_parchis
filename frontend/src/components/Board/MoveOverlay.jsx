// frontend/src/components/Board/MoveOverlay.jsx
import { COLORS } from '../../constants/gameConstants';
import { cellCenter, cellPolygon } from '../../utils/boardGeometry';

const ORIGIN_GAP = 16;
const ARROW_END_GAP = 8;
const ARROW_WIDTH = 8;
const CASING_WIDTH = 12;
const DASHED_WIDTH = 4;
const DASHED_CASING_WIDTH = 8;
const DASH = '8 8';
const TAG_HEIGHT = 24;
const TAG_GAP = 4;
const TAG_OFFSET_Y = -24;
const TAG_FONT = 16;
const PIN_BADGE_RADIUS = 8;
const TAG_COLORS = { move: '#263238', bonus: '#6A1B9A', capture: '#C62828', active: COLORS.highlight };

const shiftTowards = (from, to, by) => {
    const dx = to.x - from.x;
    const dy = to.y - from.y;
    const length = Math.hypot(dx, dy);
    if (!length || length <= by) return from;
    return { x: from.x + (dx / length) * by, y: from.y + (dy / length) * by };
};

const shortenEnd = (from, to, by) => shiftTowards(to, from, by);

const offsetOf = (list, i) => list.slice(0, i).filter((o) => o.destino === list[i].destino).length;

/** Lo único que se escribe en la flecha: el dado (o bono) que hay que usar. */
const tagText = (step) => (step.esBono ? `+${step.pasos}` : String(step.pasos));

const tagWidth = (text) => (text.length > 2 ? 40 : 32);

/**
 * Obtiene el punto exacto de la ficha que debe moverse si sigue en la casilla
 * de origen; de lo contrario (p. ej. 2º paso de la misma ficha) usa el centro de la casilla.
 */
const originPointOf = (step, pieceSpots) => {
    const spot = pieceSpots?.get(step.ficha);
    if (spot && spot.position === step.origen) {
        return { x: spot.x, y: spot.y, radius: spot.radius, exactPiece: true };
    }
    const center = cellCenter(step.origen);
    return center ? { ...center, radius: 12, exactPiece: false } : null;
};

/**
 * Marcador de origen preciso sobre la ficha que hay que escoger:
 * enmarca la ficha exacta y, cuando hay varios pasos, pone su número de orden
 * CENTRADO sobre la ficha.
 */
const OriginPin = ({ step, pieceSpots, badge = null, dashed = false }) => {
    const origin = originPointOf(step, pieceSpots);
    if (!origin) return null;
    const ringRadius = origin.radius + 4;

    return (
        <g transform={`translate(${origin.x}, ${origin.y})`}>
            <circle
                r={ringRadius}
                fill="none"
                stroke="#000"
                strokeWidth="4"
                opacity={dashed ? 0.72 : 0.96}
            />
            <circle
                r={ringRadius}
                fill="none"
                stroke={COLORS.highlight}
                strokeWidth="2"
                strokeDasharray={dashed ? '4 4' : undefined}
            />
            {badge != null && (
                <>
                    <circle r={PIN_BADGE_RADIUS} fill={COLORS.highlight} stroke="#000" strokeWidth="2" />
                    <text
                        textAnchor="middle"
                        dominantBaseline="central"
                        fontSize="12"
                        fontWeight="bold"
                        fontFamily="Arial, sans-serif"
                        fill="#111111"
                    >
                        {badge}
                    </text>
                </>
            )}
        </g>
    );
};

/**
 * Línea guía amarilla: nace en el borde de la ficha exacta a escoger y recorre
 * siempre el centro geométrico exacto de cada casilla hasta la punta de flecha.
 */
const Arrow = ({ step, pieceSpots, dashed = false }) => {
    const origin = originPointOf(step, pieceSpots);
    const pathCells = step.camino?.length ? step.camino : [step.destino];
    const pathCenters = pathCells.map(cellCenter).filter(Boolean);
    if (!origin || pathCenters.length === 0) return null;

    const points = [{ x: origin.x, y: origin.y }, ...pathCenters];
    if (points.length < 2) return null;

    points[0] = shiftTowards(points[0], points[1], ORIGIN_GAP);
    const last = points.length - 1;
    points[last] = shortenEnd(points[last - 1], points[last], ARROW_END_GAP);
    const polyPoints = points.map((p) => `${p.x},${p.y}`).join(' ');

    return (
        <g opacity={dashed ? 0.84 : 1}>
            <polyline
                points={polyPoints}
                fill="none"
                stroke="#000"
                strokeWidth={dashed ? DASHED_CASING_WIDTH : CASING_WIDTH}
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeDasharray={dashed ? DASH : undefined}
                opacity={0.64}
            />
            <polyline
                points={polyPoints}
                fill="none"
                stroke={COLORS.highlight}
                strokeWidth={dashed ? DASHED_WIDTH : ARROW_WIDTH}
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeDasharray={dashed ? DASH : undefined}
                markerEnd={dashed ? 'url(#move-arrow-small)' : 'url(#move-arrow)'}
            />
        </g>
    );
};

/**
 * Etiqueta del destino: solo el número del dado a usar.
 * Color: gris = normal, rojo = come, morado = bono, dorado = recomendada.
 */
const DestinationTag = ({ step, active = false, offset = 0, onClick }) => {
    const shape = cellPolygon(step.destino);
    const anchor = cellCenter(step.destino);
    if (!shape || !anchor) return null;
    const text = tagText(step);
    const width = tagWidth(text);
    const y = anchor.y + TAG_OFFSET_Y + offset * (TAG_HEIGHT + TAG_GAP);
    let fill = TAG_COLORS.move;
    if (step.esBono) fill = TAG_COLORS.bonus;
    if (step.captura) fill = TAG_COLORS.capture;
    if (active) fill = TAG_COLORS.active;

    return (
        <g>
            {onClick && <polygon className="pick-target" points={shape} pointerEvents="all" onClick={onClick} />}
            <g transform={`translate(${anchor.x}, ${y})`}>
                <title>{`${text} pasos${step.captura ? ' · come' : ''}`}</title>
                <rect
                    x={-width / 2}
                    y={-TAG_HEIGHT / 2}
                    width={width}
                    height={TAG_HEIGHT}
                    rx={TAG_HEIGHT / 2}
                    fill={fill}
                    stroke="#000"
                    strokeWidth="2"
                />
                <text
                    textAnchor="middle"
                    dominantBaseline="central"
                    fontSize={TAG_FONT}
                    fontWeight="bold"
                    fontFamily="Arial, sans-serif"
                    fill={active ? '#111111' : '#FFFFFF'}
                >
                    {text}
                </text>
            </g>
        </g>
    );
};

const Target = ({ position }) => {
    const shape = cellPolygon(position);
    if (!shape) return null;
    return (
        <polygon
            className="reco-ring"
            points={shape}
            fill="none"
            stroke={COLORS.highlight}
            strokeWidth="4"
            strokeLinejoin="round"
        />
    );
};

const SingleMove = ({ step, pieceSpots, active }) => (
    <>
        <OriginPin step={step} pieceSpots={pieceSpots} />
        <Arrow step={step} pieceSpots={pieceSpots} />
        <Target position={step.destino} />
        <DestinationTag step={step} active={active} />
    </>
);

const ArrowHead = ({ id, size }) => (
    <marker
        id={id}
        viewBox="0 0 12 12"
        refX="8"
        refY="6"
        markerUnits="userSpaceOnUse"
        markerWidth={size}
        markerHeight={size}
        orient="auto"
    >
        <path d="M0,0 L12,6 L0,12 L3,6 z" fill={COLORS.highlight} stroke="#000" strokeWidth="1" strokeLinejoin="round" />
    </marker>
);

const MoveOverlay = ({ plan = [], preview = null, choices = [], recommendedIndex = null, pieceSpots = null, onPick }) => {
    let content = null;

    if (preview) {
        content = <SingleMove step={preview} pieceSpots={pieceSpots} active={false} />;
    } else if (choices.length > 0) {
        const arrows = recommendedIndex == null ? choices : choices.filter((o) => o.indice === recommendedIndex);
        content = (
            <>
                <OriginPin step={choices[0]} pieceSpots={pieceSpots} />
                {arrows.map((o) => <Arrow key={`a-${o.indice}`} step={o} pieceSpots={pieceSpots} />)}
                {choices.map((o, i) => (
                    <DestinationTag
                        key={o.indice}
                        step={o}
                        active={o.indice === recommendedIndex}
                        offset={offsetOf(choices, i)}
                        onClick={onPick ? () => onPick(o.indice) : undefined}
                    />
                ))}
            </>
        );
    } else if (plan.length === 1) {
        content = <SingleMove step={plan[0]} pieceSpots={pieceSpots} active />;
    } else if (plan.length > 1) {
        content = (
            <>
                {plan.map((step, i) => (
                    <OriginPin key={`p-${i}`} step={step} pieceSpots={pieceSpots} badge={i + 1} dashed={i > 0} />
                ))}
                {plan.map((step, i) => <Arrow key={`a-${i}`} step={step} pieceSpots={pieceSpots} dashed={i > 0} />)}
                {plan.map((step, i) => (
                    <DestinationTag
                        key={`t-${i}`}
                        step={step}
                        active={i === 0}
                        offset={offsetOf(plan, i)}
                    />
                ))}
            </>
        );
    }

    return (
        <g pointerEvents="none">
            <defs>
                <ArrowHead id="move-arrow" size={20} />
                <ArrowHead id="move-arrow-small" size={16} />
            </defs>
            {content}
        </g>
    );
};

export default MoveOverlay;