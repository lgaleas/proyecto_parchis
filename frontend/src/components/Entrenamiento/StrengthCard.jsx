// frontend/src/components/Entrenamiento/StrengthCard.jsx
import { useState } from 'react';
import { useStrengthJob } from '../../hooks/useGameReports';
import Icon from '../Icon/Icon';
import { Notice } from '../ui/Feedback';
import { Card, Gauge } from '../Informes/charts';
import { pct } from '../../utils/informes';

const MIN_GAMES = 2; // se juegan en pares (StrengthRequest.partidas >= 2)

// veredicto del backend -> [chip, texto, tono del medidor]
const VERDICTS = {
    candidato: ['success', 'Gana el candidato', 'good'],
    rival: ['danger', 'Gana el rival', 'bad'],
    empate: ['', 'Empate técnico', ''],
};

// rival del backend -> nombre (cuando no es un modelo)
const RIVAL_NAMES = { heuristica: 'Heurística', ia: 'IA', azar: 'Al azar' };

/** Fuerza de un modelo en partidas por pares: mismos dados y colores cambiados. */
const StrengthCard = ({ models, locked }) => {
    const usable = models.filter((m) => m.compatible);
    const [candidate, setCandidate] = useState('');
    const [rival, setRival] = useState('');
    const [games, setGames] = useState('400');
    const job = useStrengthJob();
    const result = job.job?.resultado;
    const count = Number(games);
    const invalid = !Number.isInteger(count) || count < MIN_GAMES;

    const handleRun = () => job.run({
        modelo: candidate || null,
        rival: rival || null,
        partidas: count,
        profundidad: 0,
    });

    return (
        <Card
            title="Medir fuerza"
            hint="Partidas en pares con los mismos dados y colores cambiados: la suerte se cancela en gran parte."
        >
            <div className="train-grid">
                <label className="field">
                    <span className="label">Candidato</span>
                    <select value={candidate} onChange={(e) => setCandidate(e.target.value)}>
                        <option value="">Modelo en uso</option>
                        {usable.map((m) => <option key={m.ruta} value={m.ruta}>{m.ruta}</option>)}
                    </select>
                </label>
                <label className="field">
                    <span className="label">Rival</span>
                    <select value={rival} onChange={(e) => setRival(e.target.value)}>
                        <option value="">Heurística</option>
                        {usable.map((m) => <option key={m.ruta} value={m.ruta}>{m.ruta}</option>)}
                    </select>
                </label>
                <label className="field" title="Se juegan en pares">
                    <span className="label">Partidas</span>
                    <input
                        value={games}
                        inputMode="numeric"
                        aria-invalid={invalid}
                        className={invalid ? 'invalid' : undefined}
                        onChange={(e) => setGames(e.target.value)}
                    />
                    {invalid && <span className="hint error">Un entero de {MIN_GAMES} o más.</span>}
                </label>
            </div>
            <div className="train-actions">
                <button className="primary" disabled={locked || job.busy || invalid} onClick={handleRun}>
                    <Icon name={job.running ? 'loader' : 'scale'} spin={job.running} />
                    {job.running ? 'Evaluando…' : 'Medir fuerza'}
                </button>
            </div>
            {job.error && <Notice tone="danger">{job.error}</Notice>}
            {result?.rivales?.length > 0 && (
                <div className="table-scroll">
                    <table className="data-table">
                        <thead>
                            <tr>
                                <th scope="col">Rival</th>
                                <th scope="col" className="num">Pares</th>
                                <th scope="col" className="num">Victorias</th>
                                <th scope="col">Veredicto</th>
                            </tr>
                        </thead>
                        <tbody>
                            {result.rivales.map((r) => {
                                const [chip, text, tone] = VERDICTS[r.veredicto] ?? VERDICTS.empate;
                                return (
                                    <tr key={r.rival}>
                                        <td>{r.modelo ?? RIVAL_NAMES[r.rival] ?? r.rival}</td>
                                        <td className="num">{r.pares}</td>
                                        <td className="num" title={`± ${pct(r.margen)}`}>
                                            <Gauge value={r.victorias} tone={tone}>{pct(r.victorias, 0)}</Gauge>
                                        </td>
                                        <td><span className={`chip ${chip}`}>{text}</span></td>
                                    </tr>
                                );
                            })}
                        </tbody>
                    </table>
                </div>
            )}
        </Card>
    );
};

export default StrengthCard;