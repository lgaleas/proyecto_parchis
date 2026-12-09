// frontend/src/components/Informes/Resumen.jsx
import { Card, Empty, Kpi, LineChart } from './charts';
import { Notice } from '../ui/Feedback';
import Registro from './Registro';
import { fixed, modelHint, pct, pctAxis, pts, toneOf, whyVerdict } from '../../utils/informes';

const MIN_SCALE = 0.01;
const HALF = 50;

const WHY_HINT = 'Puntos de probabilidad de ganar por partida. Dados: lo que te dieron frente a tu rival. '
    + 'Tu juego: lo que regaló tu rival menos lo que regalaste tú.';

/** Una barra que sale del centro: a la derecha te favorece, a la izquierda favorece al rival. */
const Split = ({ label, value, scale, total }) => (
    <li className={`split-row${total ? ' total' : ''}`}>
        <span className="split-label">{label}</span>
        <span className="split-track" aria-hidden="true">
            <span
                className={`split-bar ${value >= 0 ? 'up' : 'down'}`}
                style={{ '--size': `${Math.min(HALF, (Math.abs(value) / scale) * HALF)}%` }}
            />
        </span>
        <b className={`split-value num ${toneOf(value)}`}>{pts(value)} pts</b>
    </li>
);

const WhyCard = ({ r, measure }) => {
    const verdict = whyVerdict(r);
    if (!verdict) {
        return <Card title="¿Suerte o juego?"><Empty>{modelHint(measure, 'la suerte y tu juego')}</Empty></Card>;
    }
    const rows = [['Dados', r.suerteNeta], ['Tu juego', r.ventaja], ['Total', r.suerteNeta + r.ventaja]];
    const scale = Math.max(MIN_SCALE, ...rows.map(([, value]) => Math.abs(value)));
    const [tone, text] = verdict;
    return (
        <Card title="¿Suerte o juego?" hint={WHY_HINT}>
            <Notice tone={tone}>{text}</Notice>
            <ul className="split-list">
                {rows.map(([label, value], i) => (
                    <Split key={label} label={label} value={value} scale={scale} total={i === rows.length - 1} />
                ))}
            </ul>
            <div className="split-axis" aria-hidden="true">
                <span>a favor del rival</span>
                <span>a tu favor</span>
            </div>
        </Card>
    );
};

/** Fichas que comes frente a las que te comen, en una sola barra. */
const Duel = ({ made, suffered }) => {
    const total = made + suffered;
    const share = total ? (made / total) * 100 : HALF;
    return (
        <div className="duel" role="img" aria-label={`Comes ${fixed(made)} y te comen ${fixed(suffered)} fichas por partida`}>
            <span className="duel-side"><b className="good">{fixed(made)}</b>comes</span>
            <span className="duel-track" style={{ '--share': `${share}%` }} />
            <span className="duel-side">te comen<b className="bad">{fixed(suffered)}</b></span>
        </div>
    );
};

const TableCard = ({ r }) => (
    <Card title="En la mesa" hint="Media por partida.">
        {r.comesPorPartida != null && <Duel made={r.comesPorPartida} suffered={r.teComenPorPartida} />}
        <div className="kpi-grid compact">
            <Kpi label="Sigues a la IA" value={pct(r.siguiendoIA, 0)} />
            <Kpi label="Remontadas" value={r.remontadas ?? '—'} tone="good" sub="ganadas que parecían perdidas" />
            <Kpi label="Derrumbes" value={r.derrumbes ?? '—'} tone="bad" sub="perdidas que parecían ganadas" />
        </div>
    </Card>
);

const EvolutionCard = ({ rows }) => (
    <Card wide title="Tu % con la IA, partida a partida" hint="La banda es el margen al 95 %: se estrecha con más partidas.">
        {rows.length ? (
            <LineChart
                label="Porcentaje de victorias acumulado"
                series={[{ id: 'victorias', tone: 'accent', dots: rows.length <= 60, points: rows.map((e) => [e.partida, e.victorias]) }]}
                bands={[{ id: 'margen', tone: 'accent', points: rows.map((e) => [e.partida, e.bajo, e.alto]) }]}
                refs={[{ y: 0.5, label: '50%' }]}
                yDomain={[0, 1]}
                xInteger
                formatY={pctAxis}
                xTitle="Partida (en orden)"
                height={240}
            />
        ) : <Empty>Aún no hay partidas terminadas.</Empty>}
    </Card>
);

/**
 * Resumen en cuatro respuestas, cada dato una sola vez: cómo vas (con tu
 * registro de la app), por qué ganas o pierdes, qué pasa en la mesa y cómo
 * evoluciona tu % con la IA.
 */
const Resumen = ({ data, measure, onRefresh }) => {
    const { resumen: r, evolucion, registro } = data;
    return (
        <div className="report-grid">
            <Registro data={registro} onChange={onRefresh} />
            {r.partidas > 0 && (
                <>
                    <WhyCard r={r} measure={measure} />
                    <TableCard r={r} />
                    <EvolutionCard rows={evolucion} />
                </>
            )}
        </div>
    );
};

export default Resumen;