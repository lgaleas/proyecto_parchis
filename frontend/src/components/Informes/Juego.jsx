// frontend/src/components/Informes/Juego.jsx
import { useCalibrationJob } from '../../hooks/useGameReports';
import { BarChart, Card, Empty, Kpi, Legend, ScatterChart } from './charts';
import Section from './Section';
import Icon from '../Icon/Icon';
import { Notice } from '../ui/Feedback';
import {
    LEVELS, RESULTS, RESULT_LEGEND, SIDES, around0, bandLabel, errPts, hour, laneLabel, modelHint, pct, pctAxis, pts,
    stakeLabel, when,
} from '../../utils/informes';

const marginPts = (v) => (v * 100).toFixed(1);

/** Suerte total y suerte pura (sin el efecto de cuántos dobles salen ni tus rotadas). */
const SideLuck = ({ name, side, games }) => (
    <Kpi
        label={`Suerte · ${name}`}
        value={`${pts(side.porPartida)} pts`}
        tone={side.alerta ? 'bad' : undefined}
        sub={(
            <>
                ± {marginPts(side.margen)} · {games} partidas
                {side.alerta && <> <Icon name="alert" size={12} /></>}
                <br />
                sin dobles ni gemas {pts(side.pura)} ± {marginPts(side.puraMargen)}
                {side.puraAlerta && <> <Icon name="alert" size={12} /></>}
            </>
        )}
    />
);

/** Suerte pura del rival en cada bote: si sube con el bote, rota más cuando hay más en juego. */
const RivalLuckByStake = ({ rows }) => (
    <Card
        wide
        title="Suerte del rival por bote"
        hint="Sin el efecto de cuántos dobles salen. Con dados justos y sin gemas ronda 0 en todos los botes; si sube con el bote, el rival rota más cuando hay más en juego."
    >
        <div className="table-scroll">
            <table className="data-table">
                <thead>
                    <tr>
                        <th scope="col">Bote</th>
                        <th scope="col" className="num">Partidas</th>
                        <th scope="col" className="num">Suerte pura por partida</th>
                    </tr>
                </thead>
                <tbody>
                    {rows.map((b) => (
                        <tr key={b.bote}>
                            <td><b>{stakeLabel(b.bote)}</b></td>
                            <td className="num">{b.partidas}</td>
                            <td className={`num${b.alerta ? ' cell-alert' : ''}`}>
                                {pts(b.pura)} <span className="muted">± {marginPts(b.margen)}</span>
                                {b.alerta && <Icon name="alert" size={12} />}
                            </td>
                        </tr>
                    ))}
                </tbody>
            </table>
        </div>
    </Card>
);

const CoherenceCard = ({ data, byId, onPick }) => (
    <Card title="Coherencia de la red" hint="Sesgo > 0: la red infravalora tu posición justo antes de tirar.">
        <div className="table-scroll">
            <table className="data-table">
                <thead>
                    <tr>
                        <th scope="col">Fichas en el pasillo</th>
                        <th scope="col" className="num">Tiradas</th>
                        <th scope="col" className="num">Error</th>
                        <th scope="col" className="num">Sesgo</th>
                    </tr>
                </thead>
                <tbody>
                    {data.grupos.map((row) => (
                        <tr key={row.grupo}>
                            <td>{laneLabel(row.grupo)}</td>
                            <td className="num">{row.tiradas}</td>
                            <td className="num">{row.error == null ? '—' : (row.error * 100).toFixed(1)}</td>
                            <td className="num">{pts(row.sesgo)}</td>
                        </tr>
                    ))}
                </tbody>
            </table>
        </div>
        <span className="label">Las más incoherentes</span>
        <div className="table-scroll">
            <table className="data-table">
                <tbody>
                    {data.peores.map((row) => (
                        <tr key={`${row.partida}-${row.hora}`} className="pickable" onClick={() => onPick(row.partida)}>
                            <td>{byId.has(row.partida) ? when(byId.get(row.partida).inicio) : '—'} · {hour(row.hora)}</td>
                            <td className="num">pasillo {row.pasillo}</td>
                            <td className="num">{pts(row.desfase)}</td>
                        </tr>
                    ))}
                </tbody>
            </table>
        </div>
    </Card>
);

const MeterCalibrationCard = ({ byId, wide, onPick }) => {
    const job = useCalibrationJob();
    const result = job.job?.resultado;

    return (
        <Card
            wide={wide}
            title="Calibración del medidor"
            hint="Compara la P(ganar) del medidor con el % real de victorias simulando partidas completas IA contra IA."
        >
            <div className="train-actions">
                <button className="primary" disabled={job.busy} onClick={() => job.run()}>
                    <Icon name={job.running ? 'loader' : 'scale'} spin={job.running} />
                    {job.running ? 'Simulando…' : 'Calibrar medidor'}
                </button>
                {result && <span className="chip">{result.posiciones} posiciones · {result.partidas} partidas</span>}
            </div>
            {job.error && <Notice tone="danger">{job.error}</Notice>}
            {result?.total && (
                <>
                    <div className="kpi-grid compact">
                        <Kpi label="Medidor medio" value={pct(result.total.medidor)} />
                        <Kpi label="Real simulado" value={pct(result.total.real)} sub={`± ${pct(result.total.margen)}`} />
                        <Kpi label="Sesgo" value={`${pts(result.total.sesgo)} pts`} sub={`error medio ${errPts(result.total.errorMedio)}`} />
                    </div>
                    <BarChart
                        label="Medidor frente al resultado simulado"
                        categories={result.porTramo.map((b) => `${pctAxis(b.desde)}–${pctAxis(b.hasta)}`)}
                        series={[
                            {
                                id: 'medidor',
                                name: 'Medidor',
                                tone: 'muted',
                                values: result.porTramo.map((b) => b.medidor),
                            },
                            {
                                id: 'real',
                                name: 'Real',
                                tone: 'brand',
                                values: result.porTramo.map((b) => b.real),
                                errors: result.porTramo.map((b) => b.margen),
                                titles: result.porTramo.map((b) => `${pctAxis(b.desde)}–${pctAxis(b.hasta)}: real ${pct(b.real)} ± ${pct(b.margen)} · ${b.posiciones} posiciones`),
                            },
                        ]}
                        yDomain={[0, 1]}
                        formatY={pctAxis}
                        xTitle="Tramo del medidor"
                        height={200}
                    />
                    <Legend items={[{ label: 'Medidor', tone: 'muted' }, { label: 'Real simulado', tone: 'brand' }]} />
                    {result.peores?.length > 0 && (
                        <>
                            <span className="label">Mayor discrepancia</span>
                            <div className="table-scroll">
                                <table className="data-table">
                                    <thead>
                                        <tr>
                                            <th scope="col">Partida</th>
                                            <th scope="col" className="num">Paso</th>
                                            <th scope="col" className="num">Medidor</th>
                                            <th scope="col" className="num">Real (95%)</th>
                                        </tr>
                                    </thead>
                                    <tbody>
                                        {result.peores.map((w) => (
                                            <tr
                                                key={`${w.partida}-${w.numero}`}
                                                className="pickable"
                                                onClick={() => onPick(w.partida)}
                                            >
                                                <td>{byId.has(w.partida) ? when(byId.get(w.partida).inicio) : '—'} · {hour(w.hora)}</td>
                                                <td className="num">#{w.numero} (pasillo {w.pasillo})</td>
                                                <td className="num">{pct(w.medidor)}</td>
                                                <td className="num">{pct(w.real)} <span className="muted">± {pct(w.margen)}</span></td>
                                            </tr>
                                        ))}
                                    </tbody>
                                </table>
                            </div>
                        </>
                    )}
                </>
            )}
        </Card>
    );
};

const Juego = ({ data, measure, onPick }) => {
    const { suerte, nivel, coherencia, partidas } = data;

    if (!suerte) {
        return <Card title="Suerte y nivel"><Empty>{modelHint(measure, 'la suerte y los errores')}</Empty></Card>;
    }

    const byId = new Map(partidas.map((g) => [g.id, g]));
    const bands = suerte.porTramo;
    const rated = partidas.filter((g) => g.errorRival != null && g.suerteNeta != null);
    const rivalLuck = suerte.porLado.rivales;
    const rivalPicks = rivalLuck.puraAlerta && rivalLuck.pura > 0;
    const rivalDoubles = !rivalPicks && rivalLuck.alerta && rivalLuck.porPartida > 0;
    const tiers = nivel?.porTercio ?? [];

    return (
        <>
            <Section icon="dice" title="Suerte">
                <div className="kpi-grid">
                    {SIDES.map(([key, name]) => (
                        <SideLuck key={key} name={name} side={suerte.porLado[key]} games={suerte.partidas} />
                    ))}
                    <Kpi label="Ganadas con suerte en contra" value={`${suerte.ganadasConSuerteEnContra} de ${suerte.ganadas}`} tone="good" />
                    <Kpi label="Perdidas con suerte a favor" value={`${suerte.perdidasConSuerteAFavor} de ${suerte.perdidas}`} tone="bad" />
                </div>

                {rivalPicks && (
                    <Notice tone="danger">
                        Tus rivales se quedan con mejores tiradas de lo que permite el azar, incluso sin el efecto de los dobles:
                        huella de rotar con gemas. Mira en qué botes.
                    </Notice>
                )}
                {rivalDoubles && (
                    <Notice tone="info">
                        La suerte de más de tus rivales se explica por cuántos dobles salen, no por qué tiradas se quedan:
                        no es huella de gemas. Mira los dobles en «Dados».
                    </Notice>
                )}

                <div className="report-grid">
                    <Card
                        title="¿Cambian los dados según cómo vas?"
                        hint="Suerte media por tirada según tu P(ganar). Con dados justos todas las barras rozan el 0."
                    >
                        <BarChart
                            label="Suerte por tramo"
                            categories={bands.map(bandLabel)}
                            series={SIDES.map(([key, name, tone]) => ({
                                id: key,
                                name,
                                tone,
                                values: bands.map((b) => b[key].media),
                                errors: bands.map((b) => b[key].margen),
                                titles: bands.map((b) => `${name} · ${bandLabel(b)}: ${pts(b[key].media, 2)} ± ${(b[key].margen * 100).toFixed(2)} (${b[key].tiradas} tiradas)${b[key].alerta ? ' · fuera del azar' : ''}`),
                            }))}
                            formatY={(v) => pts(v, 1)}
                            yTitle="Puntos por tirada"
                        />
                        <Legend items={SIDES.map(([, name, tone]) => ({ label: name, tone }))} />
                    </Card>

                    <Card title="Suerte neta según el resultado" hint="Media por partida y margen al 95%.">
                        <BarChart
                            label="Suerte neta según el resultado"
                            categories={suerte.porResultado.map((row) => `${RESULTS[row.resultado].label}s`)}
                            series={[{
                                id: 'suerte',
                                tone: 'mine',
                                values: suerte.porResultado.map((row) => row.media),
                                errors: suerte.porResultado.map((row) => row.margen),
                                tones: suerte.porResultado.map((row) => RESULTS[row.resultado].tone),
                                titles: suerte.porResultado.map((row) => `${RESULTS[row.resultado].label}s (${row.partidas}): ${pts(row.media, 2)} ± ${(row.margen * 100).toFixed(1)}`),
                            }]}
                            formatY={(v) => pts(v, 1)}
                            height={240}
                        />
                    </Card>

                    {suerte.rivalPorBote.length > 0 && <RivalLuckByStake rows={suerte.rivalPorBote} />}
                </div>
            </Section>

            <Section icon="target" title="Nivel de juego">
                <div className="report-grid">
                    {nivel && (
                        <Card
                            title="Tu error frente al de tus rivales"
                            hint="Error medio por decisión según la red sin buscar (0 = perfecto). Si sigues a la IA, tu error es sobre todo la búsqueda a dos tiradas corrigiendo a la red. Barras: victorias según el nivel del rival."
                        >
                            <div className="kpi-grid compact">
                                <Kpi label="Tu error" value={errPts(nivel.mio)} />
                                <Kpi label="Rivales · media" value={errPts(nivel.rivalMedia)} />
                            </div>
                            {tiers.length > 0 && (
                                <BarChart
                                    label="Victorias según el nivel del rival"
                                    categories={tiers.map((t) => LEVELS[t.grupo])}
                                    series={[{
                                        id: 'victorias',
                                        tone: 'won',
                                        values: tiers.map((t) => t.ganadas / t.partidas),
                                        titles: tiers.map((t) => `${LEVELS[t.grupo]}: ${t.ganadas}/${t.partidas} · error ${errPts(t.error)} · ventaja ${pts(t.ventaja)}`),
                                    }]}
                                    refs={[{ y: 0.5, label: '50%' }]}
                                    yDomain={[0, 1]}
                                    formatY={pctAxis}
                                    height={200}
                                />
                            )}
                        </Card>
                    )}

                    <Card
                        wide={!nivel}
                        title="Cada rival es una persona distinta"
                        hint="Más a la derecha, rival más flojo. Arriba, dados a tu favor. Toca un punto."
                    >
                        {rated.length ? (
                            <>
                                <ScatterChart
                                    label="Nivel del rival frente a tu suerte"
                                    points={rated.map((g) => ({
                                        id: g.id,
                                        x: g.errorRival,
                                        y: g.suerteNeta,
                                        tone: RESULTS[g.resultado].tone,
                                        title: `${when(g.inicio)} · error del rival ${errPts(g.errorRival)} · suerte ${pts(g.suerteNeta)}`,
                                    }))}
                                    xDomain={[0, Math.max(0.005, ...rated.map((g) => g.errorRival)) * 1.1]}
                                    yDomain={around0(rated.map((g) => g.suerteNeta))}
                                    formatX={errPts}
                                    formatY={(v) => pts(v, 0)}
                                    xTitle="Error medio del rival (pts)"
                                    yTitle="Tu suerte neta (pts)"
                                    onPick={onPick}
                                />
                                <Legend items={RESULT_LEGEND} />
                            </>
                        ) : <Empty />}
                    </Card>
                </div>
            </Section>

            <Section icon="scale" title="Calibración de la IA">
                <div className="report-grid">
                    {coherencia && <CoherenceCard data={coherencia} byId={byId} onPick={onPick} />}
                    <MeterCalibrationCard byId={byId} wide={!coherencia} onPick={onPick} />
                </div>
            </Section>
        </>
    );
};

export default Juego;