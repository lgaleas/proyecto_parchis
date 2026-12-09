// frontend/src/components/Informes/Replay/Transport.jsx
import Icon from '../../Icon/Icon';
import { SPEEDS } from './replay';

/** Controles de la repetición: paso a paso, por turnos y velocidad. */
const Transport = ({ index, last, running, speed, onGo, onToggle, onTurn, onSpeed }) => (
    <>
        <div className="replay-controls" role="group" aria-label="Controles de la repetición">
            <button className="ghost" disabled={index === 0} onClick={() => onGo(0)} aria-label="Al principio" title="Al principio (Inicio)">
                <Icon name="skip-back" />
            </button>
            <button disabled={index === 0} onClick={() => onGo(index - 1)} aria-label="Paso anterior" title="Paso anterior (←)">
                <Icon name="chevron-left" />
            </button>
            <button className="primary replay-play" onClick={onToggle} title="Reproducir o pausar (Espacio)">
                <Icon name={running ? 'pause' : 'play'} />
                {running ? 'Pausa' : 'Ver'}
            </button>
            <button disabled={index === last} onClick={() => onGo(index + 1)} aria-label="Paso siguiente" title="Paso siguiente (→)">
                <Icon name="chevron-right" />
            </button>
            <button className="ghost" disabled={index === last} onClick={() => onGo(last)} aria-label="Al final" title="Al final (Fin)">
                <Icon name="skip-forward" />
            </button>
        </div>
        <div className="replay-turns" role="group" aria-label="Saltar por turnos">
            <button className="ghost" disabled={index === 0} onClick={() => onTurn(-1)} title="Turno anterior (↑)">
                <Icon name="arrow-up" />
                <span>Turno anterior</span>
            </button>
            <button className="ghost" disabled={index === last} onClick={() => onTurn(1)} title="Turno siguiente (↓)">
                <Icon name="arrow-down" />
                <span>Turno siguiente</span>
            </button>
        </div>
        <div className="field">
            <span className="label">Velocidad</span>
            <div className="segmented replay-speed" role="group" aria-label="Velocidad de la repetición">
                {SPEEDS.map((value) => (
                    <button
                        key={value}
                        className={value === speed ? 'active' : undefined}
                        aria-pressed={value === speed}
                        onClick={() => onSpeed(value)}
                    >
                        {value}x
                    </button>
                ))}
            </div>
        </div>
    </>
);

export default Transport;