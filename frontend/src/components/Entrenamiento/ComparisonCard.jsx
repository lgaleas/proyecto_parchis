// frontend/src/components/Entrenamiento/ComparisonCard.jsx
import { useState } from 'react';
import { useComparisonJob } from '../../hooks/useGameReports';
import Icon from '../Icon/Icon';
import { Notice } from '../ui/Feedback';
import { Card, Gauge } from '../Informes/charts';
import { fixed, pct } from '../../utils/informes';

// rasgo del backend (comparar.TRAITS) -> texto
const TRAITS = {
    come: 'Fichas que come',
    avance: 'Casillas que avanza',
    riesgo: 'Fichas en riesgo',
    bloqueos: 'Bloqueos propios',
    pasillo: 'Fichas en pasillo o meta',
    fuera: 'Fichas fuera de casa',
};

/** En qué tiradas reales de tus partidas deciden distinto dos modelos. */
const ComparisonCard = ({ models, locked }) => {
    const usable = models.filter((m) => m.compatible);
    const inUse = models.find((m) => m.enUso)?.ruta ?? '';
    const [nuevo, setNuevo] = useState('');
    const [viejo, setViejo] = useState('');
    const job = useComparisonJob();
    const result = job.job?.resultado;
    const chosenNew = nuevo || usable.find((m) => !m.enUso)?.ruta || usable[0]?.ruta || '';
    const same = chosenNew === (viejo || inUse);

    return (
        <Card
            title="Comparar estilo entre dos modelos"
            hint="Juega las tiradas con decisión de tus partidas con los dos modelos y mide en qué difieren."
        >
            <div className="train-grid">
                <label className="field">
                    <span className="label">Modelo nuevo</span>
                    <select value={chosenNew} onChange={(e) => setNuevo(e.target.value)}>
                        {usable.map((m) => <option key={m.ruta} value={m.ruta}>{m.ruta}</option>)}
                    </select>
                </label>
                <label className="field">
                    <span className="label">Referencia</span>
                    <select value={viejo} onChange={(e) => setViejo(e.target.value)}>
                        <option value="">Modelo en uso</option>
                        {usable.map((m) => <option key={m.ruta} value={m.ruta}>{m.ruta}</option>)}
                    </select>
                </label>
            </div>
            <div className="train-actions">
                <button
                    className="primary"
                    disabled={locked || job.busy || !chosenNew || same}
                    onClick={() => job.run({ nuevo: chosenNew, viejo: viejo || null })}
                >
                    <Icon name={job.running ? 'loader' : 'chart'} spin={job.running} />
                    {job.running ? 'Comparando…' : 'Comparar decisiones'}
                </button>
                {same && <span className="hint">Elige dos modelos distintos.</span>}
                {result && !same && (
                    <span className="chip">{result.discrepancias} discrepancias en {result.tiradas} tiradas</span>
                )}
            </div>
            {job.error && <Notice tone="danger">{job.error}</Notice>}
            {result?.estilo?.length > 0 && (
                <div className="table-scroll">
                    <table className="data-table">
                        <thead>
                            <tr>
                                <th scope="col">Rasgo (nuevo frente a referencia)</th>
                                <th scope="col" className="num">Más</th>
                                <th scope="col" className="num">Menos</th>
                                <th scope="col" className="num">Diferencia media</th>
                            </tr>
                        </thead>
                        <tbody>
                            {result.estilo.map((row) => (
                                <tr key={row.rasgo}>
                                    <td>{TRAITS[row.rasgo] ?? row.rasgo}</td>
                                    <td className="num"><Gauge value={row.mas} tone="brand">{pct(row.mas, 0)}</Gauge></td>
                                    <td className="num"><Gauge value={row.menos}>{pct(row.menos, 0)}</Gauge></td>
                                    <td className="num">{fixed(row.media, 2)}</td>
                                </tr>
                            ))}
                        </tbody>
                    </table>
                </div>
            )}
        </Card>
    );
};

export default ComparisonCard;