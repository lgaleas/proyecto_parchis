// frontend/src/components/Informes/PartidaDetalle.jsx
import { useState } from 'react';
import { useGameAnalysis, useGameReport } from '../../hooks/useGameReports';
import Icon from '../Icon/Icon';
import { Loading, Notice } from '../ui/Feedback';
import { BarChart, Card, Empty, Kpi, Legend, LineChart } from './charts';
import Repeticion from './Repeticion';
import { RESULTS, errPts, hour, pct, pts, toneOf, when } from '../../utils/informes';
import { describePlay, formatAmount } from '../../utils/texts';

const SIDE_LEGEND = [{ label: 'Tú', tone: 'mine' }, { label: 'Rival', tone: 'rival' }];
const TABS = [['repeticion', 'Repetición', 'play'], ['analisis', 'Suerte y errores', 'chart']];

const Summary = ({ game }) => (
    <div className="kpi-grid compact">
        <Kpi label="Tiradas" value={`${game.tiradasMias}/${game.tiradasRival}`} sub="tú / rival" />
        <Kpi label="Capturas" value={`${game.comes}-${game.teComen}`} sub="comes / te comen" />
        <Kpi label="Duración" value={`${game.minutos} min`} sub={`${game.rotadas} gemas`} />
        <Kpi
            label="Bote"
            value={game.bote == null ? '—' : formatAmount(game.bote)}
            sub={`sigues a la IA ${pct(game.siguiendoIA, 0)}`}
        />
    </div>
);

const decisionsText = (n) => `${n} ${n === 1 ? 'decisión real' : 'decisiones reales'}`;

const RivalLine = ({ rival }) => {
    if (!rival) return null;
    if (rival.error == null) {
        return (
            <Notice tone="info">
                Rival con pocas decisiones reales ({rival.decisiones} de {rival.minimo}): sin datos para juzgar su nivel.
            </Notice>
        );
    }
    return (
        <div className="chip-row">
            <span className="chip info">Error del rival {errPts(rival.error)} pts</span>
            <span className="chip">{decisionsText(rival.decisiones)}</span>
            {rival.mejorQue != null && (
                <span className="chip">Mejor que el {pct(rival.mejorQue, 0)} de tus {rival.otrosRivales} rivales</span>
            )}
            {rival.categoria && <span className="chip">Rival {rival.categoria}</span>}
        </div>
    );
};

const ReviewedRolls = ({ rolls }) => (
    <Card wide title="Tus decisiones revisadas" hint="Alerta = otra jugada gana con claridad (≥ 2 pts, contando el margen).">
        <div className="table-scroll">
            <table className="data-table">
                <thead>
                    <tr>
                        <th scope="col">Jugada</th>
                        <th scope="col" className="num">IA</th>
                        <th scope="col" className="num">Simulado</th>
                        <th scope="col" className="num">Frente a la tuya</th>
                    </tr>
                </thead>
                {rolls.map((roll) => {
                    const flagged = roll.opciones.some((o) => o.mejor);
                    return (
                        <tbody key={roll.numero}>
                            <tr className="group-row">
                                <td colSpan={4}>
                                    #{roll.numero} · {hour(roll.hora)} · dados {roll.dados[0]}-{roll.dados[1]}
                                    {flagged && <> <span className="chip warning"><Icon name="alert" size={12} />mejorable</span></>}
                                </td>
                            </tr>
                            {roll.opciones.map((o, i) => (
                                <tr key={i} className={o.elegida ? 'chosen' : undefined}>
                                    <td>
                                        {o.elegida && <><span className="chip accent">Tu jugada</span>{' '}</>}
                                        {describePlay(o.jugada)}
                                    </td>
                                    <td className="num">{pct(o.ia)}</td>
                                    <td className="num">{pct(o.simulado)} <span className="muted">± {pct(o.margen)}</span></td>
                                    <td className={`num${o.mejor ? ' cell-alert' : ''}`}>
                                        {o.elegida ? '—' : `${pts(o.diferencia, 2)} ± ${(o.margenDiferencia * 100).toFixed(2)}`}
                                        {o.mejor && <Icon name="alert" size={12} />}
                                    </td>
                                </tr>
                            ))}
                        </tbody>
                    );
                })}
            </table>
        </div>
    </Card>
);

const Measured = ({ game }) => {
    const rolls = game.tiradas;
    const numbers = rolls.map((r) => String(r.numero));
    const sideTone = (r) => (r.mia ? 'mine' : 'rival');
    const who = (r) => (r.mia ? 'Tú' : 'Rival');
    let edgeTone;
    if (game.ventaja != null) edgeTone = game.ventaja >= 0 ? 'good' : 'bad';

    return (
        <>
            <div className="kpi-grid">
                <Kpi
                    label="Suerte neta"
                    value={`${pts(game.suerteNeta)} pts`}
                    tone={game.suerteNeta == null ? undefined : toneOf(game.suerteNeta) || undefined}
                    sub={`tú ${pts(game.suerteMia)} · rival ${pts(game.suerteRival)}`}
                />
                <Kpi label="Ventaja de juego" value={`${pts(game.ventaja)} pts`} tone={edgeTone} />
                <Kpi
                    label="Error por decisión real"
                    value={`${errPts(game.errorMio)} / ${errPts(game.errorRival)}`}
                    sub="tú / rival"
                />
            </div>

            <RivalLine rival={game.rival} />

            <div className="report-grid">
                <Card wide title="Ventaja de juego acumulada" hint="Lo que regaló el rival menos lo que regalaste tú.">
                    <LineChart
                        label="Ventaja de juego acumulada"
                        series={[{ id: 'ventaja', tone: 'won', points: rolls.map((r) => [r.numero, r.ventajaAcumulada]) }]}
                        refs={[{ y: 0 }]}
                        xInteger
                        formatY={(v) => pts(v, 0)}
                        xTitle="Tirada"
                        yTitle="Puntos"
                    />
                </Card>

                <Card title="Suerte de cada tirada" hint="Arriba, a tu favor; abajo, a favor del rival.">
                    <BarChart
                        label="Suerte de cada tirada"
                        categories={numbers}
                        series={[{
                            id: 'suerte',
                            tone: 'mine',
                            values: rolls.map((r) => (r.suerte == null ? null : (r.mia ? r.suerte : -r.suerte))),
                            tones: rolls.map(sideTone),
                            titles: rolls.map((r) => `#${r.numero} · ${who(r)} ${r.dados[0]}-${r.dados[1]}${r.rotadas ? ` (${r.rotadas} gemas)` : ''} · ${pts(r.suerte)} para quien tira`),
                        }]}
                        formatY={(v) => pts(v, 0)}
                        xTitle="Tirada"
                        yTitle="Para ti (pts)"
                    />
                    <Legend items={SIDE_LEGEND} />
                </Card>

                <Card title="Error de cada decisión real" hint="Solo tiradas con al menos 1 punto entre la mejor y la peor jugada. Rival arriba, tú abajo.">
                    <BarChart
                        label="Error de cada decisión real"
                        categories={numbers}
                        series={[{
                            id: 'error',
                            tone: 'rival',
                            values: rolls.map((r) => (r.importante ? (r.mia ? -r.error : r.error) : null)),
                            tones: rolls.map(sideTone),
                            titles: rolls.map((r) => `#${r.numero} · ${who(r)} ${r.dados[0]}-${r.dados[1]} · perdió ${errPts(r.error)} pts`),
                        }]}
                        formatY={(v) => errPts(Math.abs(v))}
                        xTitle="Tirada"
                        yTitle="Pts perdidos"
                    />
                    <Legend items={SIDE_LEGEND} />
                </Card>
            </div>
        </>
    );
};

const Analysis = ({ id, measured }) => {
    const { data, error, loading } = useGameReport(id);
    const analysisJob = useGameAnalysis(id);

    if (error) return <Notice tone="danger">{error}</Notice>;
    if (loading || !data) {
        return <Loading>{measured ? 'Cargando…' : 'Midiendo esta partida con la IA…'}</Loading>;
    }
    const hasLuck = data.tiradas.some((r) => r.suerte != null);
    const reviewed = analysisJob.job?.resultado?.tiradas ?? data.analisis;

    return (
        <>
            {hasLuck ? <Measured game={data} /> : <Empty>Hace falta el modelo para medir la suerte y los errores.</Empty>}
            {hasLuck && (
                <section className={`measure-bar ${analysisJob.running ? 'info' : 'success'}`} aria-live="polite">
                    <span className={`chip ${analysisJob.running ? 'info' : 'brand'}`}>
                        <Icon name={analysisJob.running ? 'loader' : 'scale'} size={12} spin={analysisJob.running} />
                        {analysisJob.running ? 'Simulando' : 'Monte Carlo'}
                    </span>
                    <p className="measure-text">
                        {analysisJob.running
                            ? 'Simulando partidas completas…'
                            : 'Compara tus jugadas con las alternativas de la IA.'}
                    </p>
                    <button className="primary" disabled={analysisJob.busy} onClick={() => analysisJob.run()}>
                        <Icon name="rotate" spin={analysisJob.running} />
                        {reviewed ? 'Volver a simular' : 'Analizar decisiones'}
                    </button>
                    {analysisJob.error && <p className="hint error">{analysisJob.error}</p>}
                </section>
            )}
            {reviewed && <div className="report-grid"><ReviewedRolls rolls={reviewed} /></div>}
        </>
    );
};

const PartidaDetalle = ({ id, summary, onClose }) => {
    const [tab, setTab] = useState(TABS[0][0]);
    const result = summary ? RESULTS[summary.resultado] : null;

    return (
        <div className="drawer-backdrop" onClick={onClose}>
            <aside
                className="drawer"
                role="dialog"
                aria-modal="true"
                aria-label="Detalle de la partida"
                onClick={(e) => e.stopPropagation()}
            >
                <header className="drawer-head">
                    <h2>{summary ? when(summary.inicio) : 'Partida'}</h2>
                    {result && <span className={`chip ${result.chip}`}>{result.label}</span>}
                    <button className="ghost" onClick={onClose}><Icon name="x" />Cerrar <kbd>Esc</kbd></button>
                </header>

                {summary && <Summary game={summary} />}

                <nav className="tabs" role="tablist" aria-label="Vistas de la partida">
                    {TABS.map(([key, text, icon]) => (
                        <button
                            key={key}
                            role="tab"
                            aria-selected={tab === key}
                            className={`tab${tab === key ? ' active' : ''}`}
                            onClick={() => setTab(key)}
                        >
                            <Icon name={icon} />
                            {text}
                        </button>
                    ))}
                </nav>

                {tab === 'repeticion'
                    ? <Repeticion id={id} />
                    : <Analysis id={id} measured={summary?.suerteNeta != null} />}
            </aside>
        </div>
    );
};

export default PartidaDetalle;