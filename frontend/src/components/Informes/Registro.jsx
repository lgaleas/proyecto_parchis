// frontend/src/components/Informes/Registro.jsx
import { useState } from 'react';
import { useAppRecord } from '../../hooks/useAppRecord';
import Icon from '../Icon/Icon';
import { Notice } from '../ui/Feedback';
import { Card, LineChart } from './charts';
import { pct, when } from '../../utils/informes';
import { parseCount } from '../../utils/texts';

// [clave del backend, texto, tono]. Dorado = la IA, como en toda la app.
const ROWS = [
    ['conIA', 'Con la IA', 'accent'],
    ['app', 'En la app', 'mine'],
    ['sinIA', 'Sin la IA', 'muted'],
];

const HINT = 'Con la IA: tus partidas terminadas aquí. En la app: lo que escribiste más lo que terminaste aquí '
    + 'después. Sin la IA: la diferencia. La raya marca el 50 %.';

const RateRow = ({ label, tone, rate }) => (
    <li className={`rate-row tone-${tone}`}>
        <span className="rate-label">{label}</span>
        <span className="rate-track">
            <progress className="rate-fill" max={1} value={rate.porcentaje} aria-label={`${label}: ${pct(rate.porcentaje)}`} />
            <span className="rate-half" aria-hidden="true" />
        </span>
        <b className="rate-value">{pct(rate.porcentaje, 1)}</b>
        <span className="rate-count">{rate.ganadas}/{rate.partidas}</span>
    </li>
);

/** Lo que te falta para igualar tu % con la IA, en una cifra. */
const Goal = ({ data }) => {
    const { conIA, app, igualar } = data;
    if (!app) return null;
    if (!conIA.partidas) {
        return <Notice tone="info">Aún no terminaste partidas con la IA: juega alguna para compararte.</Notice>;
    }
    if (igualar?.victorias == null) {
        return <Notice tone="info">Con la IA aún no has perdido: un 100 % no se puede igualar.</Notice>;
    }
    if (igualar.victorias === 0) {
        return <Notice tone="success" icon="trophy">Tu % de la app ya iguala al que llevas con la IA.</Notice>;
    }
    return (
        <p className="goal">
            <b className="goal-number">{igualar.victorias}</b>
            <span>
                victorias seguidas para que tu % de la app iguale el <b>{pct(conIA.porcentaje, 1)}</b> que llevas con la IA
            </span>
        </p>
    );
};

const Projection = ({ data }) => (
    <div className="chart-block">
        <span className="label">Si sigues ganando como con la IA</span>
        <LineChart
            label="Proyección de tu % en la app"
            series={[{ id: 'proyeccion', tone: 'mine', points: data.proyeccion.map((p) => [p.partidas, p.porcentaje]) }]}
            refs={[{ y: data.conIA.porcentaje, tone: 'accent', label: 'con la IA' }]}
            xInteger
            formatY={(v) => pct(v, 1)}
            xTitle="Partidas más"
            height={160}
        />
    </div>
);

const NumberInput = ({ label, value, invalid, error, onChange }) => (
    <label className="field">
        <span className="label">{label}</span>
        <input
            value={value}
            inputMode="numeric"
            aria-invalid={invalid}
            className={invalid ? 'invalid' : undefined}
            onChange={(e) => onChange(e.target.value)}
        />
        {invalid && <span className="hint error">{error}</span>}
    </label>
);

/** Validación igual que RecordRequest del backend: partidas ≥ 1 y ganadas ≤ partidas. */
const RecordForm = ({ app, saving, error, onSave, onClear, onCancel }) => {
    const [games, setGames] = useState(app ? String(app.partidas) : '');
    const [wins, setWins] = useState(app ? String(app.ganadas) : '');
    const gamesValue = games.trim() ? parseCount(games) : null;
    const winsValue = wins.trim() ? parseCount(wins) : null;
    const gamesBad = gamesValue === null || gamesValue < 1;
    const winsBad = winsValue === null || (!gamesBad && winsValue > gamesValue);

    return (
        <div className="record-form">
            <NumberInput
                label="Partidas en la app"
                value={games}
                invalid={games.trim() !== '' && gamesBad}
                error="Un entero de 1 o más."
                onChange={setGames}
            />
            <NumberInput
                label="Ganadas en la app"
                value={wins}
                invalid={wins.trim() !== '' && winsBad}
                error="Un entero que no pase de las partidas."
                onChange={setWins}
            />
            <div className="record-actions">
                <button className="primary" disabled={saving || gamesBad || winsBad} onClick={() => onSave(gamesValue, winsValue)}>
                    <Icon name={saving ? 'loader' : 'save'} spin={saving} />
                    Guardar
                </button>
                {onCancel && <button className="ghost" disabled={saving} onClick={onCancel}>Cancelar</button>}
                {app && (
                    <button className="ghost" disabled={saving} onClick={onClear}>
                        <Icon name="trash" />
                        Quitar
                    </button>
                )}
            </div>
            {error && <p className="hint error">{error}</p>}
        </div>
    );
};

/** ¿Cómo vas? Tu % con la IA frente al de la app, y cuánto te falta para igualarlo. */
const Registro = ({ data, onChange }) => {
    const [editing, setEditing] = useState(false);
    const record = useAppRecord(() => {
        setEditing(false);
        onChange?.();
    });
    const { app } = data;
    const rows = ROWS.filter(([key]) => data[key]?.partidas > 0);
    const formOpen = editing || !app;

    return (
        <Card wide title="¿Cómo vas?" hint={HINT}>
            {rows.length > 0 && (
                <ul className="rate-list">
                    {rows.map(([key, label, tone]) => <RateRow key={key} label={label} tone={tone} rate={data[key]} />)}
                </ul>
            )}
            <Goal data={data} />
            {app && data.proyeccion.length > 0 && <Projection data={data} />}
            {formOpen ? (
                <>
                    {!app && (
                        <p className="hint">
                            Escribe las partidas y victorias que marca la app: verás tu % real y cuánto te falta para
                            igualar el de la IA. Después se actualiza solo con cada partida que termines aquí.
                        </p>
                    )}
                    <RecordForm
                        key={app ? `${app.partidas}-${app.ganadas}` : 'nuevo'}
                        app={app}
                        saving={record.saving}
                        error={record.error}
                        onSave={record.save}
                        onClear={record.clear}
                        onCancel={app ? () => setEditing(false) : null}
                    />
                </>
            ) : (
                <div className="record-actions">
                    <span className="chip"><Icon name="clock" size={12} />Escrito el {when(data.fecha)}</span>
                    <button className="ghost" onClick={() => setEditing(true)}>
                        <Icon name="pencil" />
                        Corregir
                    </button>
                </div>
            )}
        </Card>
    );
};

export default Registro;