// frontend/src/components/Piece/Piece.jsx
import { COLORS } from '../../constants/gameConstants';
import { nestSlot, pieceSlot } from '../../utils/boardGeometry';
import { useWalk } from '../../hooks/useWalk';
import { isMine, pieceNumber, place } from '../../utils/texts';

const SHADOW_OFFSET = 4;
const RING_GAP = 8;
const SELECTED_GAP = 4;
const FOCUS_GAP = 8;
const HIGHLIGHT_RADIUS = 4;
const INNER_RING_INSET = 4;
const RECO_SCALE = 4 / 3;
const ACTIVATE_KEYS = new Set(['Enter', ' ']);

const labelOf = (piece) => `${isMine(piece.id) ? 'Tu ficha' : 'Ficha rival'} ${pieceNumber(piece.id)} · ${place(piece.position)}`;

/**
 * Ficha del tablero. Camina casilla a casilla (useWalk) a la velocidad de
 * `speed` ('live' en la partida, 'replay' en la repetición). Si se puede
 * elegir, es un botón accesible: foco con Tab, Enter/Espacio la activa (sin
 * disparar los atajos globales) y un anillo dorado marca el foco.
 */
const Piece = ({
    piece, color, nest, isSelectable, isSelected,
    isRecommended = false, isDimmed = false, onClick, slotIndex = 0, slotCount = 1, speed = 'replay',
}) => {
    const { position, walking, hopMs } = useWalk(piece.id, piece.position, speed);
    const arrived = position === piece.position;
    const spot = position === 'home'
        ? nestSlot(nest, piece.homeSlot)
        : pieceSlot(position, arrived ? slotIndex : 0, arrived ? slotCount : 1);
    if (!spot) return null;

    const { x: px, y: py, radius, hit } = spot;
    const label = labelOf(piece);

    const classes = ['piece'];
    if (isSelectable) classes.push('selectable');
    if (isSelectable && !isSelected && !isDimmed) classes.push('glow');
    if (isDimmed) classes.push('dimmed');
    if (walking) classes.push('walking');

    const activate = () => onClick(piece.id);
    const handleKeyDown = (event) => {
        if (!ACTIVATE_KEYS.has(event.key)) return;
        event.preventDefault();
        event.stopPropagation();
        activate();
    };

    return (
        <g
            className={classes.join(' ')}
            style={{ transform: `translate(${px}px, ${py}px)`, '--hop': `${hopMs}ms` }}
            role={isSelectable ? 'button' : undefined}
            tabIndex={isSelectable ? 0 : undefined}
            aria-label={isSelectable ? label : undefined}
            aria-pressed={isSelectable ? isSelected : undefined}
            onClick={isSelectable ? activate : undefined}
            onKeyDown={isSelectable ? handleKeyDown : undefined}
        >
            <title>{label}</title>

            {isRecommended && (
                <circle r={radius * RECO_SCALE + RING_GAP} className="reco-ring" fill="none" stroke={COLORS.highlight} strokeWidth="4" />
            )}

            <g transform={isRecommended ? `scale(${RECO_SCALE})` : undefined}>
                <circle className="piece-shadow" cx={0} cy={SHADOW_OFFSET} r={radius} fill="rgba(0,0,0,0.32)" />
                <g className="piece-lift">
                    <circle cx={0} cy={0} r={radius} fill={color} stroke={COLORS.stroke} strokeWidth="2" />
                    <circle cx={-radius / 4} cy={-radius / 4} r={HIGHLIGHT_RADIUS} fill="rgba(255,255,255,0.4)" />
                    <circle cx={0} cy={0} r={Math.max(4, radius - INNER_RING_INSET)} fill="none" stroke="rgba(255,255,255,0.2)" strokeWidth="1" />
                    {isSelected && (
                        <circle cx={0} cy={0} r={radius + SELECTED_GAP} fill="none" stroke={COLORS.selected} strokeWidth="4" />
                    )}
                </g>
            </g>

            {isSelectable && <circle className="piece-focus" r={radius + FOCUS_GAP} />}

            {isSelectable && (
                <rect x={hit.x - px} y={hit.y - py} width={hit.w} height={hit.h} fill="none" pointerEvents="all" />
            )}
        </g>
    );
};

export default Piece;