// frontend/src/components/Informes/Dados.jsx
import { useGemsJob } from '../../hooks/useGameReports';
import Icon from '../Icon/Icon';
import { BarChart, Card, Empty, Legend, LineChart } from './charts';
import Section from './Section';
import { Notice } from '../ui/Feedback';
import Exposure from './Dados/Exposure';
import { EventCell } from './Dados/cells';
import { FACES } from '../../utils/dice';
import { EVENTS, SIDES, fixed, pct, pctAxis, pts, signedZ } from '../../utils/informes';

const FACE_LABELS = FACES.map(String);
const HOME_GROUPS = [
    ['conFichasEnCasa', 'con fichas en casa'],
    ['sinFichasEnCasa', 'sin fichas en casa'],
];

const GemCalibrationCard = () => {
    const job = useGemsJob();
    const result = job.job?.resultado;

    return (
        <Card
            wide
            title="Precio de las gemas"
            hint="Mide en tus partidas terminadas cuánto gana rotar cada tirada. El consejo en vivo usa el nuevo precio al instante."
        >
            <div className="train-actions">
                <button className="primary" disabled={job.busy} onClick={() => job.run()}>
                    <Icon name={job.running ? 'loader' : 'gem'} spin={job.running} />
                    {job.running ? 'Calibrando…' : 'Calibrar con mis partidas'}
                </button>
                {result && (
                    <div className="chip-row">
                        <span className="chip">{result.partidas} partidas</span>
                        <span className="chip">{fixed(result.avancePorTirada, 1)} casillas/tirada</span>
                    </div>
                )}
            </div>
            {job.error && <Notice tone="danger">{job.error}</Notice>}
            {result?.ejemplos?.length > 0 && (
                <div className="table-scroll">
                    <table className="data-table">
                        <thead>
                            <tr>
                                <th scope="col">Tiradas restantes</th>
                                <th scope="col" className="num">Umbral 1 gema</th>
                                <th scope="col" className="num">Umbral 2 gemas</th>
                            </tr>
                        </thead>
                        <tbody>
                            {result.ejemplos.map((ex) => (
                                <tr key={ex.tiradasQueQuedan}>
                                    <td>{ex.tiradasQueQuedan}</td>
                                    <td className="num">{pts(-ex.umbralUnaGema, 1)} pts</td>
                                    <td className="num">{pts(-ex.umbralDosGemas, 1)} pts</td>
                                </tr>
                            ))}
                        </tbody>
                    </table>
                </div>
            )}
        </Card>
    );
};

const FacesCard = ({ sides, justo }) => (
    <Card title="¿Salen todas las caras por igual?" hint="Barrita = margen al 95% con dados justos.">
        <BarChart
            label="Reparto de caras"
            categories={FACE_LABELS}
            series={sides.map((s) => ({
                id: s.key,
                name: s.name,
                tone: s.tone,
                values: s.side.caras.map((c) => c.porcentaje),
                errors: s.side.caras.map(() => s.side.margenCara),
                titles: s.side.caras.map((c) => `${s.name} · cara ${c.cara}: ${pct(c.porcentaje)} (${c.cuenta}) · z ${signedZ(c.z)}`),
            }))}
            refs={[{ y: justo.cara, label: 'justo' }]}
            formatY={pctAxis}
            xTitle="Cara"
        />
        <Legend items={sides.map((s) => ({ label: `${s.name} · ${s.side.tiradas * 2} dados`, tone: s.tone }))} />
        <div className="chip-row">
            {sides.map((s) => (
                <span key={s.key} className={`chip${s.side.alertaChi2 ? ' warning' : ''}`}>
                    {s.name} χ² {s.side.chi2.toFixed(1)}
                    {s.side.alertaChi2 && <Icon name="alert" size={12} />}
                </span>
            ))}
            <span className="chip muted">justo &lt; {justo.limiteChi2.toFixed(1)}</span>
        </div>
    </Card>
);

const SumsCard = ({ sides, justo }) => (
    <Card title="Suma de los dos dados" hint="La punteada es lo que darían unos dados justos.">
        <LineChart
            label="Reparto de las sumas"
            series={[
                ...sides.map((s) => ({
                    id: s.key,
                    tone: s.tone,
                    dots: true,
                    points: s.side.sumas.map((x) => [x.suma, x.porcentaje]),
                })),
                { id: 'justo', tone: 'muted', dashed: true, points: justo.sumas.map((x) => [x.suma, x.porcentaje]) },
            ]}
            xDomain={[2, 12]}
            xInteger
            formatY={pctAxis}
            xTitle="Suma"
        />
        <Legend items={[...sides.map((s) => ({ label: s.name, tone: s.tone })), { label: 'Justo', tone: 'muted' }]} />
        <div className="chip-row">
            {sides.map((s) => (
                <span key={s.key} className={`chip${s.side.alertaMedia ? ' warning' : ''}`}>
                    {s.name} media {s.side.media == null ? '—' : s.side.media.toFixed(2)}
                    {s.side.alertaMedia && <Icon name="alert" size={12} />}
                </span>
            ))}
            <span className="chip muted">justo {justo.media.toFixed(2)}</span>
        </div>
    </Card>
);

const eventRows = (sides) => sides.flatMap((s) => [
    { id: `${s.key}-todas`, who: s.name, scope: '', group: s.side },
    ...HOME_GROUPS.map(([key, text]) => ({ id: `${s.key}-${key}`, who: s.name, scope: text, group: s.side[key] })),
]);

const EventsCard = ({ sides, justo, eventKeys }) => (
    <Card wide title="Eventos frente a dados justos" hint="Con alerta solo si |z| > 3 y hay muchas tiradas: con pocas, los extremos salen por azar.">
        <div className="table-scroll">
            <table className="data-table">
                <thead>
                    <tr>
                        <th scope="col">Quién</th>
                        <th scope="col" className="num">Tiradas</th>
                        {eventKeys.map((key) => (
                            <th key={key} scope="col" className="num">
                                {EVENTS[key]} <span className="muted">{pct(justo[key])}</span>
                            </th>
                        ))}
                    </tr>
                </thead>
                <tbody>
                    {eventRows(sides).map((row) => (
                        <tr key={row.id}>
                            <td>
                                <b>{row.who}</b>
                                {row.scope && <span className="muted"> · {row.scope}</span>}
                            </td>
                            <td className="num">{row.group.tiradas}</td>
                            {eventKeys.map((key) => {
                                const event = row.group.eventos.find((e) => e.evento === key);
                                return (
                                    <td key={key} className="num">
                                        {row.group.tiradas && event ? <EventCell event={event} /> : '—'}
                                    </td>
                                );
                            })}
                        </tr>
                    ))}
                </tbody>
            </table>
        </div>
    </Card>
);

const DriftCard = ({ deriva, sides }) => (
    <Card
        wide
        title="¿Se acumulan eventos de más?"
        hint="Observados menos esperados con dados justos. Si la curva sale de la banda gris (±2σ) y no vuelve, los dados no parecen justos."
    >
        <div className="chart-grid">
            {Object.entries(deriva).map(([key, drift]) => {
                const longest = sides.reduce((a, s) => (drift[s.key].length > a.length ? drift[s.key] : a), []);
                return (
                    <div key={key} className="chart-block">
                        <span className="label">{EVENTS[key]}</span>
                        {longest.length ? (
                            <LineChart
                                label={`Deriva de ${EVENTS[key]}`}
                                bands={[{ id: 'sigma', tone: 'muted', points: longest.map((p) => [p.tirada, -p.banda, p.banda]) }]}
                                series={sides.map((s) => ({
                                    id: s.key,
                                    tone: s.tone,
                                    points: drift[s.key].map((p) => [p.tirada, p.valor]),
                                }))}
                                refs={[{ y: 0 }]}
                                xInteger
                                formatY={(v) => v.toFixed(0)}
                                xTitle="Tiradas (sin rotadas)"
                                height={200}
                            />
                        ) : <Empty />}
                    </div>
                );
            })}
        </div>
        <Legend items={[...sides.map((s) => ({ label: s.name, tone: s.tone })), { label: 'Banda ±2σ de dados justos', tone: 'muted' }]} />
    </Card>
);

const Dados = ({ data }) => {
    const { dados, deriva, exposicion, modelo } = data;
    const { justo } = dados;
    const sides = SIDES.map(([key, name, tone]) => ({ key, name, tone, side: dados[key] }));
    const eventKeys = dados.tu.eventos.map((e) => e.evento);

    if (!dados.ambos.tiradas) {
        return <Card title="Dados"><Empty /></Card>;
    }

    return (
        <>
            {dados.rotadasExcluidas > 0 && (
                <Notice tone="info">Sin tus {dados.rotadasExcluidas} tiradas rotadas con gemas: no son azar.</Notice>
            )}

            <Section icon="dice" title="Reparto de los dados">
                <div className="report-grid">
                    <FacesCard sides={sides} justo={justo} />
                    <SumsCard sides={sides} justo={justo} />
                </div>
            </Section>

            <Section icon="alert" title="Eventos y exposición">
                <div className="report-grid">
                    <EventsCard sides={sides} justo={justo} eventKeys={eventKeys} />
                    {exposicion && <Exposure data={exposicion} />}
                </div>
            </Section>

            {Object.keys(deriva).length > 0 && (
                <Section icon="trend-up" title="Deriva acumulada">
                    <div className="report-grid">
                        <DriftCard deriva={deriva} sides={sides} />
                    </div>
                </Section>
            )}

            {modelo && (
                <Section icon="gem" title="Gemas">
                    <div className="report-grid">
                        <GemCalibrationCard />
                    </div>
                </Section>
            )}
        </>
    );
};

export default Dados;