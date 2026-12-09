// frontend/src/components/Informes/Partidas.jsx
import { useState } from 'react';
import { Card, Empty, Gauge } from './charts';
import Icon from '../Icon/Icon';
import Pager from '../ui/Pager';
import { RESULTS, money, pct, pts, range, stakeLabel, toneOf, when } from '../../utils/informes';
import { formatAmount } from '../../utils/texts';

const PAGE_SIZE = 12;
const FILTERS = [
    ['todas', 'Todas'],
    ['ganadas', 'Ganadas'],
    ['perdidas', 'Perdidas'],
    ['incompletas', 'Incompletas'],
];

const StakesCard = ({ stakes, perStake }) => (
    <Card
        wide
        title="¿Cambia algo con el bote?"
        hint={`Esperado = (2 × P(ganar) − 1) × bote, sin comisión. Hacen falta ${perStake} partidas por bote para un margen de ±10 puntos al 95%.`}
    >
        {stakes.length ? (
            <div className="table-scroll">
                <table className="data-table">
                    <thead>
                        <tr>
                            <th scope="col">Bote</th>
                            <th scope="col" className="num">Partidas</th>
                            <th scope="col" className="num">Victorias</th>
                            <th scope="col" className="num">Ventaja</th>
                            <th scope="col" className="num">Balance</th>
                            <th scope="col" className="num">Faltan</th>
                        </tr>
                    </thead>
                    <tbody>
                        {stakes.map((b) => (
                            <tr key={b.bote ?? 'todos'}>
                                <td><b>{stakeLabel(b.bote)}</b></td>
                                <td className="num">{b.ganadas}/{b.partidas}</td>
                                <td className="num" title={`Al 95%: ${range(b.intervalo)}`}>
                                    <Gauge value={b.victorias} tone={b.victorias > 0.5 ? 'good' : 'bad'}>{pct(b.victorias, 0)}</Gauge>
                                </td>
                                <td className={`num ${toneOf(b.ventaja)}`}>{pts(b.ventaja)}</td>
                                <td className={`num ${b.balance >= 0 ? 'good' : 'bad'}`}>{money(b.balance)}</td>
                                <td className={`num${b.faltan ? '' : ' good'}`}>{b.faltan || <Icon name="check" />}</td>
                            </tr>
                        ))}
                    </tbody>
                </table>
            </div>
        ) : <Empty>Ninguna partida terminada tiene bote.</Empty>}
    </Card>
);

const GamesCard = ({ games, onPick }) => {
    const [filter, setFilter] = useState('todas');
    const [page, setPage] = useState(0);

    const newest = [...games].reverse();
    const countOf = (key) => (key === 'todas' ? games.length : games.filter((g) => g.resultado === key).length);
    const visible = filter === 'todas' ? newest : newest.filter((g) => g.resultado === filter);
    const pages = Math.max(1, Math.ceil(visible.length / PAGE_SIZE));
    const current = Math.min(page, pages - 1);
    const rows = visible.slice(current * PAGE_SIZE, (current + 1) * PAGE_SIZE);

    const pickFilter = (key) => {
        setFilter(key);
        setPage(0);
    };

    return (
        <Card wide title={`Partidas (${games.length})`} hint="De la más nueva a la más antigua. Toca una fila para ver la partida.">
            <nav className="tabs" aria-label="Filtrar partidas por resultado">
                {FILTERS.map(([key, text]) => {
                    const count = countOf(key);
                    return (
                        <button
                            key={key}
                            aria-pressed={filter === key}
                            className={`tab${filter === key ? ' active' : ''}`}
                            disabled={count === 0 && key !== 'todas'}
                            onClick={() => pickFilter(key)}
                        >
                            {text}
                            <span className="chip tabular">{count}</span>
                        </button>
                    );
                })}
            </nav>
            <div className="table-scroll">
                <table className="data-table">
                    <thead>
                        <tr>
                            <th scope="col">Fecha</th>
                            <th scope="col">Resultado</th>
                            <th scope="col" className="num">Bote</th>
                            <th scope="col" className="num">Capturas</th>
                            <th scope="col" className="num">Medidor</th>
                            <th scope="col" className="num">Suerte</th>
                            <th scope="col" className="num">Juego</th>
                        </tr>
                    </thead>
                    <tbody>
                        {rows.map((g) => (
                            <tr
                                key={g.id || g.archivo}
                                className="pickable"
                                tabIndex={0}
                                onClick={() => onPick(g.id)}
                                onKeyDown={(e) => { if (e.key === 'Enter') onPick(g.id); }}
                            >
                                <td>{when(g.inicio)}</td>
                                <td><span className={`chip ${RESULTS[g.resultado].chip}`}>{RESULTS[g.resultado].label}</span></td>
                                <td className="num">{g.bote == null ? '—' : formatAmount(g.bote)}</td>
                                <td className="num">{g.comes}-{g.teComen}</td>
                                <td className="num">{g.medidorMin == null ? '—' : `${pct(g.medidorMin, 0)}–${pct(g.medidorMax, 0)}`}</td>
                                <td className={`num ${toneOf(g.suerteNeta)}`}>{pts(g.suerteNeta)}</td>
                                <td className={`num ${toneOf(g.ventaja)}`}>{pts(g.ventaja)}</td>
                            </tr>
                        ))}
                    </tbody>
                </table>
            </div>
            <Pager page={current} pages={pages} total={visible.length} size={PAGE_SIZE} onPage={setPage} />
        </Card>
    );
};

const Partidas = ({ data, onPick }) => {
    const { botes, partidas, partidasPorBote } = data;

    return (
        <div className="report-grid">
            <StakesCard stakes={botes} perStake={partidasPorBote} />
            <GamesCard games={partidas} onPick={onPick} />
        </div>
    );
};

export default Partidas;