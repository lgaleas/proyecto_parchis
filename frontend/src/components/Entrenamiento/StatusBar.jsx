// frontend/src/components/Entrenamiento/StatusBar.jsx
import Icon from '../Icon/Icon';
import { fixed, pct } from '../../utils/informes';
import { durationText, finishText } from '../../utils/tiempo';
import { PHASES, STATE } from './constants';

const EvalProgress = ({ status }) => {
    if (!status.eval_total) return null;
    const share = status.eval_hechos / status.eval_total;
    return (
        <div className="train-subprogress">
            <div className="train-progress-head">
                <span>{status.eval_etiqueta}: {status.eval_hechos} de {status.eval_total} pares</span>
                <span>{pct(share, 0)}</span>
            </div>
            <progress className="progress sub" max={status.eval_total} value={status.eval_hechos} />
        </div>
    );
};

const Eta = ({ status, eta }) => {
    if (eta == null) {
        const waiting = status.args?.profundidad > 0 ? 'la primera ronda y la primera evaluación' : 'la primera ronda';
        return (
            <p className="eta muted">
                <Icon name="clock" />
                Calculando el tiempo restante (hace falta {waiting})…
            </p>
        );
    }
    return (
        <p className="eta">
            <Icon name="clock" />
            Quedan <b>~{durationText(eta)}</b> · termina hacia las <b>{finishText(eta)}</b>
            {status.ritmo_autojuego != null && (
                <span className="muted"> · autojuego a {fixed(status.ritmo_autojuego, 1)} partidas/s</span>
            )}
        </p>
    );
};

const StatusBar = ({ status, eta, elapsed, busy, onStop, onDelete }) => {
    const [tone, label, icon] = STATE[status.estado] ?? STATE.inactivo;
    const [phaseIcon, phaseText] = PHASES[status.fase] ?? ['info', status.fase];
    const running = status.corriendo;
    const finished = !running && status.estado !== 'inactivo';
    const played = status.partidas ?? 0;
    const share = status.total ? played / status.total : 0;
    return (
        <section className={`measure-bar ${tone}`} aria-live="polite">
            <span className={`chip ${tone}`}>
                <Icon name={icon} size={12} spin={icon === 'loader'} />
                {label}
            </span>
            {running && status.fase && (
                <span className="chip"><Icon name={phaseIcon} size={12} />{phaseText}</span>
            )}
            <p className="measure-text">
                {status.mensaje || (running ? '' : 'Configura una corrida en «Nueva corrida» y pulsa «Entrenar».')}
            </p>
            {running && (
                <>
                    <button disabled={busy} onClick={() => onStop(false)}><Icon name="stop" />Detener</button>
                    <button className="ghost" disabled={busy} onClick={() => onStop(true)}>Forzar</button>
                </>
            )}
            {finished && (
                <button className="ghost" disabled={busy} onClick={onDelete}><Icon name="trash" />Borrar esta corrida</button>
            )}
            {status.total > 0 && (
                <div className="train-progress">
                    <div className="train-progress-head">
                        <span>{played.toLocaleString('es-EC')} de {status.total.toLocaleString('es-EC')} partidas · {pct(share, 1)}</span>
                        <span>{running ? `${durationText(elapsed)} en marcha` : `duró ${durationText(elapsed)}`}</span>
                    </div>
                    <progress className="progress" max={status.total} value={played} />
                    {running && <EvalProgress status={status} />}
                    {running && <Eta status={status} eta={eta} />}
                </div>
            )}
        </section>
    );
};

export default StatusBar;