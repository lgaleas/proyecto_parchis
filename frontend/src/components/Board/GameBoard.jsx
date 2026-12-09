// frontend/src/components/Board/GameBoard.jsx
import './Board.css';
import HomeBase from './HomeBase';
import PathCell from './PathCell';
import HomeRunCell from './HomeRunCell';
import CenterPiece from './CenterPiece';
import MoveOverlay from './MoveOverlay';
import CellNumbers from './CellNumbers';
import CellPicker from './CellPicker';
import LastMoveTrail from './LastMoveTrail';
import Piece from '../Piece/Piece';
import { COLORS, MY_SEAT, SEAT_PREFIX } from '../../constants/gameConstants';
import {
    MAIN_PATH,
    RED_HOME_RUN,
    GREEN_HOME_RUN,
    YELLOW_HOME_RUN,
    BLUE_HOME_RUN,
} from '../../constants/boardPaths';
import { BOARD_SIZE, FRAME, NESTS, isMetaCell, layoutBoardPieces } from '../../utils/boardGeometry';

const BOARD_RADIUS = 24;
const INNER_RADIUS = 8;

const lane = (cells) => cells.filter((cell) => !isMetaCell(cell.id));

const exitColors = (palette) => ({ 1: palette.mine, 18: palette.bottomRight, 35: palette.rival, 52: palette.topLeft });

/**
 * Tablero completo.
 * - `trail` = estela de un registro ya hecho (solo la repetición la pasa).
 * - `speed` = 'live' (fichas rápidas, partida en vivo) o 'replay'.
 */
const GameBoard = ({
    myPieces,
    rivalPieces,
    palette,
    selectablePieces,
    selectedPieceId,
    recommendedPieceId,
    onPieceClick,
    overlay = {},
    picker = null,
    trail = null,
    speed = 'replay',
    label = 'Tablero de parchís',
}) => {
    const { slotOf, pieceSpots } = layoutBoardPieces(myPieces, rivalPieces);
    const exits = exitColors(palette);
    const planPieceIds = new Set((overlay.plan ?? []).map((step) => step.ficha));

    const renderPieces = (pieces, color, nest, mine = false) => pieces.map((piece) => {
        const isPrimaryReco = mine && piece.id === recommendedPieceId;
        const isInPlan = mine && planPieceIds.has(piece.id);
        return (
            <Piece
                key={piece.id}
                piece={piece}
                color={color}
                nest={nest}
                speed={speed}
                isSelectable={selectablePieces.includes(piece.id)}
                isSelected={selectedPieceId === piece.id}
                isRecommended={isPrimaryReco}
                isDimmed={mine && Boolean(recommendedPieceId) && !isPrimaryReco && !isInPlan}
                onClick={onPieceClick}
                {...slotOf(piece)}
            />
        );
    });

    return (
        <div className="board-wrap">
            <svg
                className="board"
                width={BOARD_SIZE}
                height={BOARD_SIZE}
                viewBox={`0 0 ${BOARD_SIZE} ${BOARD_SIZE}`}
                role="group"
                aria-label={label}
            >
                <rect x="0" y="0" width={BOARD_SIZE} height={BOARD_SIZE} fill={COLORS.bgWood} rx={BOARD_RADIUS} />
                <rect
                    x={FRAME}
                    y={FRAME}
                    width={BOARD_SIZE - 2 * FRAME}
                    height={BOARD_SIZE - 2 * FRAME}
                    fill={COLORS.bgBoard}
                    rx={INNER_RADIUS}
                />

                <HomeBase nest={NESTS.topLeft} color={palette.topLeft} />
                <HomeBase nest={NESTS.rival} color={palette.rival} />
                <HomeBase nest={NESTS.mine} color={palette.mine} />
                <HomeBase nest={NESTS.bottomRight} color={palette.bottomRight} />

                <g>
                    {MAIN_PATH.map(({ num }) => <PathCell key={`path-${num}`} num={num} exitColor={exits[num]} />)}
                </g>

                <g>
                    {lane(RED_HOME_RUN).map((cell) => <HomeRunCell key={cell.id} id={cell.id} color={palette.mine} />)}
                    {lane(GREEN_HOME_RUN).map((cell) => <HomeRunCell key={cell.id} id={cell.id} color={palette.bottomRight} />)}
                    {lane(YELLOW_HOME_RUN).map((cell) => <HomeRunCell key={cell.id} id={cell.id} color={palette.rival} />)}
                    {lane(BLUE_HOME_RUN).map((cell) => <HomeRunCell key={cell.id} id={cell.id} color={palette.topLeft} />)}
                </g>

                <CenterPiece palette={palette} />

                <LastMoveTrail trail={trail} />

                <g>{renderPieces(myPieces, palette.mine, NESTS.mine, true)}</g>
                <g>{renderPieces(rivalPieces, palette.rival, NESTS.rival)}</g>

                <MoveOverlay {...overlay} pieceSpots={pieceSpots} />

                {picker && (
                    <CellPicker
                        prefix={picker.prefix}
                        nest={picker.prefix === SEAT_PREFIX[MY_SEAT] ? NESTS.mine : NESTS.rival}
                        onPick={picker.onPick}
                    />
                )}

                <CellNumbers />
            </svg>
        </div>
    );
};

export default GameBoard;