// frontend/src/components/Controls/Controls.jsx
import Icon from '../Icon/Icon';
import { rollLabel } from '../../utils/texts';

/**
 * Barra compacta de correcciones en 2 filas: deshacer/rehacer arriba y
 * corregir dados, ajustar tablero, abandono y nueva partida abajo.
 * `editing` = hay un panel de edición abierto (ajustar o abandono).
 */
const Controls = ({ game, busy, editing, lastRoll, onUndo, onRedo, onCorrect, onAdjust, onAbandon, onNewGame }) => {
    const redoable = game.porRehacer.length;
    const locked = busy || editing;
    const correctText = lastRoll
        ? `Corregir ${lastRoll.dados[0]}-${lastRoll.dados[1]}`
        : 'Corregir';

    return (
        <nav className="controls" aria-label="Correcciones y partida">
            <div className="controls-row-top">
                <button disabled={locked || !game.puedeDeshacer} onClick={onUndo} title="Deshacer último paso (←)">
                    <Icon name="undo" />
                    <span>Deshacer</span>
                    <kbd>←</kbd>
                </button>
                <button disabled={locked || !redoable} onClick={onRedo} title="Rehacer paso (R)">
                    <Icon name="redo" />
                    <span>Rehacer{redoable > 0 && ` (${redoable})`}</span>
                    <kbd>R</kbd>
                </button>
            </div>
            <div className="controls-row-bottom">
                <button
                    disabled={locked || !lastRoll}
                    onClick={onCorrect}
                    title={lastRoll ? `Corregir ${rollLabel(lastRoll)} (⌫)` : 'Corregir últimos dados'}
                >
                    <Icon name="pencil" />
                    <span>{correctText}</span>
                    <kbd>⌫</kbd>
                </button>
                <button disabled={locked} onClick={onAdjust} title="Colocar fichas manualmente">
                    <Icon name="sliders" />
                    <span>Ajustar</span>
                </button>
                <button
                    disabled={locked || Boolean(game.ganador)}
                    onClick={onAbandon}
                    title="Alguien salió de la mesa: termina la partida con quien se quedó como ganador"
                >
                    <Icon name="flag" />
                    <span>Abandono</span>
                </button>
                <button className="ghost" disabled={locked} onClick={onNewGame} title="Empezar una nueva partida">
                    <Icon name="plus" />
                    <span>Nueva</span>
                </button>
            </div>
        </nav>
    );
};

export default Controls;