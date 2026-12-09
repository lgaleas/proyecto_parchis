// frontend/src/components/DiceInput/DiceInput.jsx
import './DiceInput.css';
import Icon from '../Icon/Icon';
import { percent } from '../../utils/texts';
import { FACES, NOTABLE, findRoll, isRotate, points } from '../../utils/dice';

const previewTone = (roll, margin) => {
    if (!roll) return '';
    if (isRotate(roll, margin)) return 'must-rotate';
    if (roll.diferencia >= NOTABLE) return 'keep-good';
    if (roll.diferencia <= -NOTABLE) return 'keep-warn';
    return 'keep-flat';
};

const Verdict = ({ dice, roll, guide, disabled, onPick, onRotate, onConfirm, onCancel }) => (
    <div className="verdict" role="alert">
        <div className="verdict-top">
            <div className="verdict-badge-group">
                <span className="verdict-pill"><Icon name="rotate" /> Rótala con gema</span>
                <span className="verdict-dice tabular">{dice[0]}–{dice[1]}</span>
            </div>
            <div className="verdict-metrics tabular">
                <b className="verdict-loss">{points(roll.diferencia, 1)} pts</b>
                <span>{percent(roll.probabilidad, 1)} vs {percent(guide.media, 1)}</span>
            </div>
        </div>

        <p className="verdict-instruction">
            Rótala en tu juego y <b>marca directo los nuevos dados</b> (la gema se descuenta sola):
        </p>

        <div className="dice-pad verdict-pad">
            {FACES.map((value) => (
                <button
                    key={value}
                    className="face"
                    disabled={disabled}
                    onClick={() => onPick(value)}
                    title={`Marcar ${value} como primer dado de la nueva tirada`}
                >
                    <span className="face-main">{value}</span>
                </button>
            ))}
        </div>

        <div className="verdict-actions">
            <button className="primary verdict-rotate-btn" disabled={disabled} onClick={onRotate}>
                <Icon name="gem" />
                <span>Ya la roté</span>
                <kbd>G</kbd>
            </button>
            <button className="verdict-keep-btn" disabled={disabled} onClick={onConfirm} title="Jugar esta tirada sin gastar gema">
                <span>Dejar {dice[0]}-{dice[1]}</span>
                <kbd>Enter</kbd>
            </button>
            <button
                className="ghost"
                disabled={disabled}
                onClick={onCancel}
                title="Corregir tecleo (Esc)"
                aria-label="Cancelar y corregir los dados"
            >
                <Icon name="x" />
                <kbd>Esc</kbd>
            </button>
        </div>
    </div>
);

const DiceInput = ({
    title,
    seat,
    firstDie,
    previous,
    checking,
    verdict,
    rotations,
    left = 0,
    guide = null,
    margin = null,
    disabled,
    onPick,
    onRotate,
    onConfirm,
    onCancel,
    onRandom,
}) => {
    if (checking && verdict) {
        return (
            <section className="panel dice-input-panel is-verdict">
                <Verdict
                    dice={checking}
                    roll={verdict}
                    guide={guide}
                    disabled={disabled}
                    onPick={onPick}
                    onRotate={onRotate}
                    onConfirm={onConfirm}
                    onCancel={onCancel}
                />
            </section>
        );
    }

    const showLivePreview = firstDie !== null && guide !== null;

    return (
        <section className="panel dice-input-panel">
            <div className="dice-input-head">
                <h3 className={`turn ${seat}`}>{title}</h3>
                <div className="dice-input-badges">
                    {previous && (
                        <span className="chip info tabular" title="Corrigiendo tirada anterior">
                            <Icon name="pencil" />Era {previous[0]}-{previous[1]}
                        </span>
                    )}
                    {rotations > 0 && (
                        <button
                            type="button"
                            className="chip accent chip-btn"
                            disabled={disabled}
                            onClick={onCancel}
                            title="Cancelar gemas marcadas en este turno (Esc)"
                        >
                            <Icon name="gem" />
                            {rotations} {rotations === 1 ? 'rotada' : 'rotadas'}
                            <Icon name="x" size={12} />
                        </button>
                    )}
                    {firstDie !== null && (
                        <button
                            type="button"
                            className="chip chip-btn"
                            disabled={disabled}
                            onClick={onCancel}
                            title="Soltar el primer dado (Esc). Se ve resaltado en los dados del tablero."
                        >
                            Soltar
                            <Icon name="x" size={12} />
                        </button>
                    )}
                </div>
            </div>

            <div className={`dice-pad${showLivePreview ? ' with-preview' : ''}`}>
                {FACES.map((value) => {
                    const pairRoll = showLivePreview ? findRoll(guide, [firstDie, value]) : null;
                    const tone = previewTone(pairRoll, margin);
                    const rotatePair = pairRoll ? isRotate(pairRoll, margin) : false;
                    const selected = value === firstDie && !showLivePreview;

                    return (
                        <button
                            key={value}
                            className={`face${selected ? ' selected' : ''}${tone ? ` ${tone}` : ''}`}
                            disabled={disabled}
                            onClick={() => onPick(value)}
                            title={
                                pairRoll
                                    ? `${firstDie}-${value}: ${points(pairRoll.diferencia, 1)} pts (${percent(pairRoll.probabilidad, 1)})${rotatePair ? ' · ROTAR' : ' · QUEDARSE'}`
                                    : `Dado ${value}`
                            }
                        >
                            <span className="face-main">{showLivePreview ? `${firstDie}-${value}` : value}</span>
                            {pairRoll && (
                                <span className="face-sub tabular">
                                    {rotatePair && <Icon name="rotate" size={12} />}
                                    {points(pairRoll.diferencia)}
                                </span>
                            )}
                        </button>
                    );
                })}
            </div>

            <div className="dice-input-foot">
                <button className="ghost" disabled={disabled} onClick={onRandom}>
                    <Icon name="dice" />
                    <span>Al azar</span>
                    <kbd>X</kbd>
                </button>
                {seat === 'mine' && left > 0 ? (
                    <button
                        className="ghost gem-manual-btn"
                        disabled={disabled}
                        onClick={onRotate}
                        title="Descontar 1 gema si ya rotaste directamente en la mesa"
                    >
                        <Icon name="gem" />
                        <span>+1 rotada</span>
                    </button>
                ) : (
                    <span className="dice-input-hint">Teclado: 1 al 6 · Esc cancela</span>
                )}
            </div>
        </section>
    );
};

export default DiceInput;