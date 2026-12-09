// frontend/src/components/Informes/Dados/Exposure.jsx
import { BarChart, Card, Kpi, Legend } from '../charts';
import { Notice } from '../../ui/Feedback';
import { Alerted } from './cells';
import { pct, pctAxis, range, signedZ, stakeLabel } from '../../../utils/informes';

// alerta del backend -> [tono del aviso, icono, texto]; null = cabe en el azar
const EXPOSURE_VERDICT = {
    mas: ['danger', 'alert', 'El rival acierta más de lo que permiten dados justos: posible rotación con gemas.'],
    menos: ['info', 'info', 'El rival come menos de lo que podría.'],
};
const FAIR_VERDICT = ['success', 'check-circle', 'Te comen lo esperable con dados justos: es mala suerte, no un fallo de la IA.'];

const bandName = (t) => `${pctAxis(t.desde)}–${pctAxis(t.hasta)}`;

/** La misma prueba en cada bote: con más en juego se rota más. */
const ExposureByStake = ({ rows }) => (
    <div className="table-scroll">
        <table className="data-table">
            <thead>
                <tr>
                    <th scope="col">Bote</th>
                    <th scope="col" className="num">Expuestas</th>
                    <th scope="col" className="num">Te comieron</th>
                    <th scope="col" className="num">Esperadas</th>
                    <th scope="col" className="num">z</th>
                </tr>
            </thead>
            <tbody>
                {rows.map((b) => (
                    <tr key={b.bote}>
                        <td><b>{stakeLabel(b.bote)}</b></td>
                        <td className="num">{b.exposiciones}</td>
                        <td className="num">{b.comidas}</td>
                        <td className="num">{b.esperadas.toFixed(1)}</td>
                        <td className="num"><Alerted alert={b.alerta === 'mas'}>{signedZ(b.z)}</Alerted></td>
                    </tr>
                ))}
            </tbody>
        </table>
    </div>
);

/** Riesgo que anotó la IA antes de cada turno del rival frente a lo que de verdad te comieron. */
const Exposure = ({ data }) => {
    const [tone, icon, text] = EXPOSURE_VERDICT[data.alerta] ?? FAIR_VERDICT;
    return (
        <Card
            wide
            title="¿Te comen más de lo que predice la IA?"
            hint="Antes de cada turno rival la IA anota el riesgo de cada ficha con dados justos y aquí se compara con lo que pasó."
        >
            <div className="kpi-grid compact">
                <Kpi label="Fichas expuestas" value={data.exposiciones} />
                <Kpi label="Te comieron" value={data.comidas} sub={`IA esperaba ${data.esperadas.toFixed(1)} · z ${signedZ(data.z)}`} />
                <Kpi label="Imprevistas" value={data.imprevistas} />
            </div>
            <Notice tone={tone} icon={icon}>{text}</Notice>
            <BarChart
                label="Riesgo previsto frente a capturas reales"
                categories={data.tramos.map(bandName)}
                series={[
                    {
                        id: 'previsto',
                        name: 'Previsto',
                        tone: 'muted',
                        values: data.tramos.map((t) => t.previsto),
                    },
                    {
                        id: 'real',
                        name: 'Real',
                        tone: 'rival',
                        values: data.tramos.map((t) => t.real),
                        titles: data.tramos.map((t) => `Riesgo ${bandName(t)}: ${pct(t.real)} real (95%: ${range([t.bajo, t.alto])}) · ${t.exposiciones} exposiciones`),
                    },
                ]}
                formatY={pctAxis}
                xTitle="Riesgo previsto por la IA"
                height={200}
            />
            <Legend items={[{ label: 'Previsto', tone: 'muted' }, { label: 'Real', tone: 'rival' }]} />
            {data.porBote.length > 0 && <ExposureByStake rows={data.porBote} />}
        </Card>
    );
};

export default Exposure;