// frontend/src/components/Setup/Setup.jsx
import Icon from '../Icon/Icon';

const STAKE_PRESETS = ['', '10k', '50k', '250k', '1M', '5M'];
const ROTATION_PRESETS = ['0', '1', '2', '3', '5'];

const STAKE_ERROR = 'Escribe p. ej. 1M, 500k o 250000.';
const ROTATION_ERROR = 'Escribe un número entero.';

const Field = ({ label, icon, value, presets, error, placeholder, inputMode, onChange }) => (
    <div className="field">
        <div className="field-head">
            <span className="label label-icon"><Icon name={icon} />{label}</span>
            <div className="preset-row" role="group" aria-label={`Valores rápidos: ${label}`}>
                {presets.map((preset) => {
                    const isSelected = value.trim().toLowerCase() === preset.toLowerCase();
                    return (
                        <button
                            key={preset || 'none'}
                            type="button"
                            className={`preset-btn${isSelected ? ' active' : ''}`}
                            onClick={() => onChange(preset)}
                        >
                            {preset || 'Sin bote'}
                        </button>
                    );
                })}
            </div>
        </div>
        <input
            value={value}
            onChange={(e) => onChange(e.target.value)}
            placeholder={placeholder}
            inputMode={inputMode}
            aria-invalid={Boolean(error)}
            className={error ? 'invalid' : undefined}
        />
        {error && <span className="hint error">{error}</span>}
    </div>
);

/** Quien empieza juega con ROJO (sales por la casilla 1): el punto de cada botón es TU color. */
const StartButton = ({ kind, primary = false, disabled, shortcut, title, children, onClick }) => (
    <button
        className={`start-btn ${kind}${primary ? ' primary' : ''}`}
        disabled={disabled}
        title={title}
        onClick={onClick}
    >
        <span className="start-dot" aria-hidden="true" />
        <span>{children}</span>
        <kbd>{shortcut}</kbd>
    </button>
);

const Setup = ({ stake, maxRotations, parsed, disabled, onStakeChange, onMaxRotationsChange, onStart }) => {
    const blocked = disabled || parsed.stakeInvalid || parsed.rotationsInvalid;

    return (
        <section className="panel setup">
            <h2 className="setup-title"><Icon name="dice" size={20} />Nueva partida</h2>

            <Field
                label="Bote"
                icon="coins"
                value={stake}
                presets={STAKE_PRESETS}
                error={parsed.stakeInvalid ? STAKE_ERROR : null}
                placeholder="p. ej. 1M o 500k"
                onChange={onStakeChange}
            />

            <Field
                label="Gemas"
                icon="gem"
                value={maxRotations}
                presets={ROTATION_PRESETS}
                error={parsed.rotationsInvalid ? ROTATION_ERROR : null}
                placeholder="p. ej. 2"
                inputMode="numeric"
                onChange={onMaxRotationsChange}
            />

            <div className="start-row">
                <StartButton
                    kind="me-first"
                    primary
                    disabled={blocked}
                    shortcut="1"
                    title="Empiezas tú: juegas con ROJO"
                    onClick={() => onStart(true)}
                >
                    Empiezo yo
                </StartButton>
                <StartButton
                    kind="rival-first"
                    disabled={blocked}
                    shortcut="2"
                    title="Empieza el rival: juegas con AMARILLO"
                    onClick={() => onStart(false)}
                >
                    Empieza el rival
                </StartButton>
            </div>
        </section>
    );
};

export default Setup;