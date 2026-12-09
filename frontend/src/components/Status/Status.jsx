// frontend/src/components/Status/Status.jsx
import './Status.css';
import Icon from '../Icon/Icon';
import { MY_SEAT, seatKey } from '../../constants/gameConstants';
import { formatAmount, place } from '../../utils/texts';

const DOUBLES_BEFORE_PUNISHMENT = 2;

const doublesText = (game) => {
    const mine = game.jugadorActual === MY_SEAT;
    if (game.decision) {
        return `La última ficha que ${mine ? 'muevas' : 'mueva el rival'} vuelve a casa si sale un 3er doble.`;
    }
    const last = game.fichas[game.jugadorActual].find((p) => p.id === game.ultimaMovida);
    return typeof last?.position === 'number'
        ? `Si sale otro doble, ${mine ? 'tu ficha' : 'la ficha rival'} de la ${place(last.position)} vuelve a casa.`
        : 'Si sale otro doble, se pierde el turno.';
};

/** La fila siempre existe (altura reservada): el aviso aparece sin mover nada. */
const DoublesWarning = ({ game }) => {
    const armed = game.doblesSeguidos === DOUBLES_BEFORE_PUNISHMENT;
    return (
        <p className="status-warning">
            {armed && (
                <>
                    <span className="chip danger"><Icon name="alert" />2 dobles</span>
                    <span>{doublesText(game)}</span>
                </>
            )}
        </p>
    );
};

/**
 * Gemas: restantes/máximo y botones para cambiar el máximo a mitad de
 * partida. Nunca baja de las ya gastadas (el backend también lo impide).
 * Con máximo 0, el primer "añadir" activa la guía de rotar.
 */
const GemControl = ({ game, left, disabled, onChange }) => {
    const max = game.rotadasMax;
    const used = max - game.rotadasRestantes;
    return (
        <span className="gem-control" role="group" aria-label="Gemas para rotar dados">
            <button
                type="button"
                className="gem-step"
                disabled={disabled || max <= used}
                onClick={() => onChange(max - 1)}
                aria-label="Quitar una rotada del máximo"
                title="Quitar una rotada del máximo"
            >
                <Icon name="minus" />
            </button>
            <span
                className={`chip tabular ${left > 0 ? 'accent' : ''}`}
                title={`Gemas restantes / máximo (${used} gastadas)`}
            >
                <Icon name="gem" />{left}/{max}
            </span>
            <button
                type="button"
                className="gem-step add"
                disabled={disabled}
                onClick={() => onChange(max + 1)}
                aria-label="Añadir una rotada al máximo"
                title="Añadir una rotada al máximo"
            >
                <Icon name="plus" />
            </button>
        </span>
    );
};

const Status = ({ game, busy, gemsLeft, onMaxRotations }) => {
    if (game.ganador) {
        const iWon = game.ganador === MY_SEAT;
        return (
            <section className="panel status">
                <div className="status-head">
                    <h2 className={`turn ${seatKey(game.ganador)}`}>
                        {iWon && <Icon name="trophy" size={20} />}
                        {iWon ? '¡Ganaste!' : 'Gana el rival'}
                    </h2>
                    {game.bote != null && (
                        <span className={`chip tabular ${iWon ? 'success' : 'danger'}`}>
                            <Icon name={iWon ? 'trend-up' : 'trend-down'} />
                            {formatAmount(game.bote)}
                        </span>
                    )}
                </div>
            </section>
        );
    }

    const isMyTurn = game.jugadorActual === MY_SEAT;

    return (
        <section className="panel status">
            <div className="status-head">
                <h2 className={`turn ${seatKey(game.jugadorActual)}`}>{isMyTurn ? 'Tu turno' : 'Turno del rival'}</h2>
                <div className="status-pills">
                    {game.bote != null && (
                        <span className="chip tabular" title="Bote de la partida">
                            <Icon name="coins" />{formatAmount(game.bote)}
                        </span>
                    )}
                    <GemControl game={game} left={gemsLeft} disabled={busy} onChange={onMaxRotations} />
                    {busy ? (
                        <span className="chip info" title="La IA está calculando">
                            <Icon name="loader" spin />IA
                        </span>
                    ) : (
                        <span className="chip">
                            <Icon name={game.esperandoDados ? 'dice' : 'piece'} />
                            {game.esperandoDados ? 'Dados' : 'Jugada'}
                        </span>
                    )}
                </div>
            </div>
            <DoublesWarning game={game} />
        </section>
    );
};

export default Status;