// frontend/src/components/SeatBar/SeatBar.jsx
import Dice from '../Dice/Dice';
import Icon from '../Icon/Icon';

const SEAT_DIE_SIZE = 36; // dado de la franja (el tamaño base vive en gameConstants.DICE_SIZE)

const Placeholder = ({ waiting }) => (
    <span className={`seat-die-empty${waiting ? ' waiting' : ''}`} aria-hidden="true">?</span>
);

/**
 * Dados de la franja. Prioridad:
 * 1. `draft` = dados que se están marcando ahora ({ dados: [a, b|null], mark }): el
 *    primero queda resaltado y el segundo en espera, así se ve qué tecleaste.
 * 2. `roll` = últimos dados registrados (atenuados si ya pasó el turno o se consumieron).
 * 3. Huecos vacíos.
 */
const SeatDice = ({ seat, roll, draft, active, pending }) => {
    if (draft) {
        return draft.dados.map((value, i) => (value === null
            ? <Placeholder key={i} waiting />
            : <Dice key={i} value={value} seat={seat} mark={draft.mark} size={SEAT_DIE_SIZE} />));
    }
    if (roll) {
        return roll.dados.map((value, i) => (
            <Dice
                key={i}
                value={value}
                seat={seat}
                used={!active || pending || Boolean(roll.dadosUsados?.[i])}
                size={SEAT_DIE_SIZE}
            />
        ));
    }
    return [0, 1].map((i) => <Placeholder key={i} waiting={pending} />);
};

/**
 * Franja de jugador. Muestra los últimos dados reales registrados en la partida
 * actual (`roll` proviene de `game.ultimosDados`) o los que se están marcando (`draft`).
 */
const SeatBar = ({ seat, label, colorName, roll, draft = null, active, waiting, winner }) => {
    const pending = active && waiting;
    const turnText = seat === 'mine' ? 'Tu turno' : 'Su turno';
    let diceText = roll ? `últimos dados ${roll.dados[0]}-${roll.dados[1]}` : 'sin dados todavía';
    if (draft) diceText = 'marcando dados';

    return (
        <div
            className={`seat-bar ${seat}${active ? ' active' : ''}`}
            role="group"
            aria-label={`${label}${active ? ` · ${turnText}` : ''} · ${pending && !draft ? 'esperando dados' : diceText}`}
        >
            <div className="seat-main">
                <span className="seat-id">
                    <span className="seat-dot" />
                    <b className="seat-name">{label}</b>
                    {colorName && <span className="seat-color">{colorName}</span>}
                </span>

                <span className="seat-dice">
                    <SeatDice seat={seat} roll={roll} draft={draft} active={active} pending={pending} />
                </span>
            </div>

            <span className="seat-status">
                {winner && <span className="chip success"><Icon name="trophy" />Gana</span>}
                {active && (
                    <span className="chip seat-turn">
                        {turnText}
                        {pending && <span className="seat-turn-extra"> · tira</span>}
                    </span>
                )}
            </span>
        </div>
    );
};

export default SeatBar;