// frontend/src/components/Informes/Banca/BancaStakes.jsx
import Icon from '../../Icon/Icon';
import { Card, Gauge } from '../charts';
import { coins, pct, stakeLabel } from '../../../utils/informes';

// estado del backend -> [clase del chip, texto, icono]
const STATE = {
    recomendado: ['brand', 'Juega este', 'star'],
    prueba: ['info', 'Prueba', 'target'],
    asequible: ['success', 'Te alcanza', 'check'],
    faltan: ['warning', 'Aún no', 'clock'],
    sin_ventaja: ['', 'Sin ventaja', 'x'],
    vetado: ['danger', 'Vetado', 'stop'],
};

const RUIN_WARN = 0.05;
const RUIN_BAD = 0.2;

/** Tu p estimada: por encima de la mitad hay ventaja. */
const winTone = (p) => (p > 0.5 ? 'good' : 'bad');

const ruinTone = (ruin) => {
    if (ruin < RUIN_WARN) return 'good';
    return ruin < RUIN_BAD ? 'warn' : 'bad';
};

/** Todos los botes en una sola tabla: estado, lo que te falta, tu p y el riesgo de ruina. */
export const StakesTable = ({ data }) => {
    const { botes, simulacion } = data;
    return (
        <Card
            wide
            title="Todos los botes"
            hint={`Ruina = quedarte sin monedas para otra partida de ese bote, simulado en ${simulacion.partidas} partidas (${simulacion.caminos} veces).`}
        >
            <div className="table-scroll">
                <table className="data-table">
                    <thead>
                        <tr>
                            <th scope="col">Bote</th>
                            <th scope="col">Estado</th>
                            <th scope="col" className="num">Te faltan</th>
                            <th scope="col" className="num">Tus partidas</th>
                            <th scope="col" className="num">p estimada</th>
                            <th scope="col" className="num">Ruina</th>
                        </tr>
                    </thead>
                    <tbody>
                        {botes.map((r) => {
                            const [chip, text, icon] = STATE[r.estado] ?? STATE.sin_ventaja;
                            let missing = '—';
                            if (r.faltan != null) missing = r.faltan ? coins(r.faltan) : <Icon name="check" />;
                            return (
                                <tr key={r.bote} className={r.estado === 'recomendado' ? 'chosen' : undefined}>
                                    <td><b>{stakeLabel(r.bote)}</b></td>
                                    <td><span className={`chip ${chip}`}><Icon name={icon} size={12} />{text}</span></td>
                                    <td className={`num ${r.faltan ? 'bad' : 'good'}`}>{missing}</td>
                                    <td className="num">{r.ganadas + r.perdidas ? `${r.ganadas}-${r.perdidas}` : '—'}</td>
                                    <td className="num"><Gauge value={r.media} tone={winTone(r.media)}>{pct(r.media, 0)}</Gauge></td>
                                    <td className="num"><Gauge value={r.ruina} tone={ruinTone(r.ruina)}>{pct(r.ruina, 0)}</Gauge></td>
                                </tr>
                            );
                        })}
                    </tbody>
                </table>
            </div>
        </Card>
    );
};