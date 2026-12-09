// frontend/src/components/Informes/Banca.jsx
import './Banca.css';
import { useBankroll } from '../../hooks/useBankroll';
import { Loading, Notice } from '../ui/Feedback';
import { Kpi } from './charts';
import { coins, money, pct, when } from '../../utils/informes';
import BancaForm from './Banca/BancaForm';
import { DayPlan, Discipline, Moves, Verdict } from './Banca/BancaAdvice';
import { StakesTable } from './Banca/BancaStakes';

/** De dónde salen tus monedas actuales: lo que escribiste ± lo que pasó desde entonces. */
const coinsSub = ({ monedas: m }) => {
    if (m.partidas) return `${money(m.balance)} en ${m.partidas} partidas`;
    return m.fecha ? `escritas el ${when(m.fecha)}` : 'escritas abajo';
};

/**
 * Gestión de banca: qué bote jugar AHORA con tus monedas.
 * Orden de lectura: qué hacer, la meta de hoy, por qué, cuándo cambiar,
 * el detalle por bote y, al final, tus datos.
 */
const Banca = ({ onRefresh }) => {
    const { plan, error, saving, saveError, save, closing, closeError, close } = useBankroll(onRefresh);

    if (!plan) {
        return error
            ? <Notice tone="danger">{error}</Notice>
            : <Loading>Calculando la banca…</Loading>;
    }

    const total = plan.global;
    const games = total.ganadas + total.perdidas;

    return (
        <>
            <div className="kpi-grid">
                <Verdict data={plan} />
                <Kpi icon="coins" label="Tus monedas" value={coins(plan.monedas.estimadas)} sub={coinsSub(plan)} />
                <Kpi
                    icon="trophy"
                    label={plan.gemas ? 'Tus victorias' : 'Tus victorias sin gemas'}
                    value={games ? `${total.ganadas}-${total.perdidas}` : '—'}
                    sub={games ? `${pct(total.ganadas / games)} real · p estimada ${pct(total.media)}` : 'sin partidas todavía'}
                />
            </div>

            <div className="report-grid">
                <DayPlan data={plan} />
                <Discipline data={plan} busy={closing} error={closeError} onClose={close} />
                <Moves data={plan} />
                <StakesTable data={plan} />
                <BancaForm
                    key={JSON.stringify(plan.ajustes)}
                    settings={plan.ajustes}
                    saving={saving}
                    error={saveError}
                    onSave={save}
                />
            </div>
        </>
    );
};

export default Banca;