// frontend/src/components/Entrenamiento/PerformanceCard.jsx
import { useState } from 'react';
import { usePerformanceJob } from '../../hooks/useGameReports';
import Icon from '../Icon/Icon';
import { Notice } from '../ui/Feedback';
import { Card } from '../Informes/charts';
import { fixed, pts } from '../../utils/informes';

// [prueba del backend, texto]
const TESTS = [
    ['barrido', 'Barrido de procesos'],
    ['autojuego', 'Autojuego con procesos actuales'],
    ['consejo', 'Consejo de la web (serie vs pool)'],
];

const PointsTable = ({ points, chosen }) => (
    <div className="table-scroll">
        <table className="data-table">
            <thead>
                <tr>
                    <th scope="col">Procesos</th>
                    <th scope="col" className="num">Partidas/s</th>
                    <th scope="col" className="num">Por proceso</th>
                    <th scope="col" className="num">Decisiones/s</th>
                    <th scope="col" className="num">Segundos</th>
                </tr>
            </thead>
            <tbody>
                {points.map((p) => (
                    <tr key={p.procesos} className={p.procesos === chosen ? 'chosen' : undefined}>
                        <td>{p.procesos}</td>
                        <td className="num">{fixed(p.partidasPorSegundo, 2)}</td>
                        <td className="num">{fixed(p.porProceso, 2)}</td>
                        <td className="num">{fixed(p.decisionesPorSegundo, 0)}</td>
                        <td className="num">{fixed(p.segundos, 1)}</td>
                    </tr>
                ))}
            </tbody>
        </table>
    </div>
);

const AdviceTable = ({ cases }) => (
    <div className="table-scroll">
        <table className="data-table">
            <thead>
                <tr>
                    <th scope="col">Caso</th>
                    <th scope="col" className="num">En serie (s)</th>
                    <th scope="col" className="num">Con pool (s)</th>
                    <th scope="col" className="num">Aceleración</th>
                    <th scope="col">Mismo consejo</th>
                </tr>
            </thead>
            <tbody>
                {cases.map((c) => (
                    <tr key={c.caso}>
                        <td>{c.caso}</td>
                        <td className="num">{fixed(c.segundosSerie, 2)}</td>
                        <td className="num">{fixed(c.segundosPool, 2)}</td>
                        <td className="num">{c.aceleracion != null ? `${fixed(c.aceleracion, 1)}x` : '—'}</td>
                        <td>
                            <span className={`chip ${c.mismoConsejo ? 'success' : 'warning'}`}>
                                {c.mismoConsejo ? 'Sí' : `Δ ${pts(c.diferenciaMax, 2)}`}
                            </span>
                        </td>
                    </tr>
                ))}
            </tbody>
        </table>
    </div>
);

/**
 * Rendimiento real del sistema. Solo el barrido se puede guardar como número
 * de procesos por defecto; al guardarlo se avisa con `onSaved` para refrescar el sistema.
 */
const PerformanceCard = ({ locked, onSaved }) => {
    const [kind, setKind] = useState('barrido');
    const [saveSweep, setSaveSweep] = useState(true);
    const job = usePerformanceJob((result) => {
        if (result.guardado) onSaved?.();
    });
    const result = job.job?.resultado;
    const sweep = kind === 'barrido';

    return (
        <Card
            wide
            title="Rendimiento del sistema"
            hint="No se lanza con un entrenamiento en marcha: las cifras saldrían falseadas."
        >
            <div className="train-grid">
                <label className="field">
                    <span className="label">Prueba</span>
                    <select value={kind} onChange={(e) => setKind(e.target.value)}>
                        {TESTS.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
                    </select>
                </label>
                {sweep && (
                    <label className="toggle" title="Se guarda en ajustes/paralelo.json">
                        <input type="checkbox" checked={saveSweep} onChange={(e) => setSaveSweep(e.target.checked)} />
                        Guardar el óptimo
                    </label>
                )}
            </div>
            <div className="train-actions">
                <button
                    className="primary"
                    disabled={locked || job.busy}
                    onClick={() => job.run({ prueba: kind, guardar: sweep && saveSweep })}
                >
                    <Icon name={job.running ? 'loader' : 'cpu'} spin={job.running} />
                    {job.running ? 'Midiendo rendimiento…' : 'Medir rendimiento'}
                </button>
                {result?.elegido != null && (
                    <div className="chip-row">
                        <span className="chip brand">Óptimo: {result.elegido} procesos</span>
                        <span className="chip">Más rápido: {result.masRapido}</span>
                        {result.guardado && <span className="chip success"><Icon name="save" size={12} />Guardado</span>}
                    </div>
                )}
            </div>
            {job.error && <Notice tone="danger">{job.error}</Notice>}
            {result?.puntos?.length > 0 && <PointsTable points={result.puntos} chosen={result.elegido} />}
            {result?.casos?.length > 0 && <AdviceTable cases={result.casos} />}
        </Card>
    );
};

export default PerformanceCard;