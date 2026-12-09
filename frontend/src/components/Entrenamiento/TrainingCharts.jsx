// frontend/src/components/Entrenamiento/TrainingCharts.jsx
import { BarChart, Card, Legend, LineChart } from '../Informes/charts';
import { pctAxis } from '../../utils/informes';
import { durationText } from '../../utils/tiempo';
import { trace } from '../../utils/entrenamiento';

const PHASE_SERIES = [['brier_inicio', 'rival', 'Inicio'], ['brier_medio', 'accent', 'Medio'], ['brier_final', 'won', 'Final']];

/** Salud de la red a la vista; el detalle técnico queda plegado. */
const TrainingCharts = ({ windows, evaluations }) => {
    const timed = evaluations.filter((row) => row.segundos != null);
    const valueRows = windows.filter((row) => row.valor_medio != null && row.valor_desv != null);
    const explores = windows.some((row) => row.epsilon > 0);

    return (
        <>
            <div className="report-grid">
                <Card title="Brier por fase" hint="Error de la red contra el resultado real. Debe bajar; la punteada es no saber nada (50%).">
                    <LineChart
                        label="Brier por fase"
                        series={PHASE_SERIES.map(([key, tone]) => trace(windows, key, tone, key))}
                        refs={[{ y: 0.25, label: '50% fijo' }]}
                        xInteger
                        formatY={(value) => value.toFixed(2)}
                        xTitle="Partidas de autojuego"
                    />
                    <Legend items={PHASE_SERIES.map(([, tone, label]) => ({ label, tone }))} />
                </Card>

                <Card title="Valor predicho" hint="Media ± desviación de lo que predice la red. Si la banda se cierra, la red colapsó.">
                    <LineChart
                        label="Valor predicho"
                        series={[trace(valueRows, 'valor_medio', 'won', 'valor')]}
                        bands={[{
                            id: 'desviacion',
                            tone: 'won',
                            points: valueRows.map((row) => [row.partidas, row.valor_medio - row.valor_desv, row.valor_medio + row.valor_desv]),
                        }]}
                        refs={[{ y: 0.5 }]}
                        yDomain={[0, 1]}
                        xInteger
                        formatY={pctAxis}
                        xTitle="Partidas de autojuego"
                    />
                </Card>
            </div>

            <details className="advanced">
                <summary>Más gráficos</summary>
                <div className="report-grid">
                    <Card title="Pérdida y gradiente">
                        <LineChart
                            label="Pérdida"
                            series={[trace(windows, 'perdida', 'accent', 'perdida')]}
                            xInteger
                            formatY={(value) => value.toFixed(3)}
                            xTitle="Partidas de autojuego"
                            yTitle="Pérdida"
                            height={160}
                        />
                        <LineChart
                            label="Norma del gradiente"
                            series={[trace(windows, 'norma_grad', 'muted', 'norma')]}
                            xInteger
                            formatY={(value) => value.toFixed(2)}
                            xTitle="Partidas de autojuego"
                            yTitle="|g|"
                            height={160}
                        />
                    </Card>

                    <Card title="Ritmo de autojuego">
                        <LineChart
                            label="Ritmo de autojuego"
                            series={[trace(windows, 'partidas_por_s', 'mine', 'ritmo')]}
                            xInteger
                            formatY={(value) => value.toFixed(0)}
                            xTitle="Partidas de autojuego"
                            yTitle="partidas/s"
                            height={200}
                        />
                    </Card>

                    <Card title={explores ? 'Learning rate y exploración' : 'Learning rate'}>
                        <LineChart
                            label="Learning rate"
                            series={[trace(windows, 'lr', 'accent', 'lr')]}
                            xInteger
                            formatY={(value) => value.toExponential(0)}
                            xTitle="Partidas de autojuego"
                            yTitle="lr"
                            height={explores ? 160 : 200}
                        />
                        {explores && (
                            <LineChart
                                label="Exploración"
                                series={[trace(windows, 'epsilon', 'rival', 'epsilon')]}
                                xInteger
                                formatY={(value) => value.toFixed(2)}
                                xTitle="Partidas de autojuego"
                                yTitle="ε"
                                height={160}
                            />
                        )}
                    </Card>

                    {timed.length > 0 && (
                        <Card title="Duración de las evaluaciones">
                            <BarChart
                                label="Duración de las evaluaciones"
                                categories={timed.map((row, i) => (row.fase === 'final' ? 'final' : `#${i + 1}`))}
                                series={[{
                                    id: 'duracion',
                                    tone: 'accent',
                                    values: timed.map((row) => row.segundos / 60),
                                    titles: timed.map((row) => `${row.fase === 'final' ? 'Prueba final' : `${row.partidas} partidas`}: ${durationText(row.segundos)}`),
                                }]}
                                formatY={(value) => `${value.toFixed(0)} min`}
                                height={200}
                            />
                        </Card>
                    )}
                </div>
            </details>
        </>
    );
};

export default TrainingCharts;