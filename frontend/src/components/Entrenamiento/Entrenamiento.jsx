// frontend/src/components/Entrenamiento/Entrenamiento.jsx
import { useState } from 'react';
import './Entrenamiento.css';
import { useTraining } from '../../hooks/useTraining';
import Icon from '../Icon/Icon';
import { Loading, Notice } from '../ui/Feedback';
import { alertsOf, initialForm, parseForm } from '../../utils/entrenamiento';
import { TABS } from './constants';
import StatusBar from './StatusBar';
import { RunArgs, SystemChips } from './RunInfo';
import RunPlan from './RunPlan';
import TrainingCharts from './TrainingCharts';
import SettingsForm from './SettingsForm';
import ModelsTable from './ModelsTable';
import StrengthCard from './StrengthCard';
import ComparisonCard from './ComparisonCard';
import PerformanceCard from './PerformanceCard';
import SystemCard from './SystemCard';
import Console from './Console';

const Entrenamiento = ({ onStatusChange }) => {
    const {
        status, models, system, error, notice, busy, eta, elapsed,
        refreshSystem, start, stop, remove, apply, removeModel, saveSystem,
    } = useTraining(onStatusChange);
    const [draft, setDraft] = useState(null);
    const [tab, setTab] = useState(null);
    const form = draft ?? initialForm(models);
    const { body, invalid } = parseForm(form);
    const change = (key, value) => setDraft({ ...form, [key]: value });
    const applyPreset = (values) => setDraft({ ...form, ...values });

    const handleStart = async () => {
        if (await start(body)) {
            setDraft(null);
            setTab('corrida');
        }
    };

    const handleStop = (force) => {
        const message = force
            ? 'Forzar corta el proceso al instante: no se publica nada (la copia queda en models/_trabajo/). ¿Continuar?'
            : 'Se termina la ronda en curso (o se corta la evaluación en curso), se guarda el último modelo en models/_trabajo/ y se publica el campeón si lo hubo. ¿Detener?';
        if (window.confirm(message)) stop(force);
    };

    const handleDelete = () => {
        const message = 'Se borran los datos de esta corrida (gráficos, métricas, consola) y las copias de '
            + 'models/_trabajo/, incluido el último modelo guardado ahí. El modelo de la web, los candidatos '
            + 'y los respaldos no se tocan. ¿Borrar?';
        if (window.confirm(message)) remove().then((ok) => ok && setTab('nueva'));
    };

    const handleApply = (model) => {
        const message = `¿Usar ${model} en la web? El modelo actual se guarda en models/respaldos/ `
            + '(si sus pesos no están ya en otro archivo).';
        if (window.confirm(message)) apply(model);
    };

    const handleRemoveModel = (model) => {
        if (window.confirm(`¿Borrar ${model} del disco? No se puede deshacer.`)) removeModel(model);
    };

    if (!status) {
        return (
            <main className="report-page">
                <header className="report-head"><h1><Icon name="brain" size={24} />Entrenamiento</h1></header>
                {error ? <Notice tone="danger">{error}</Notice> : <Loading />}
            </main>
        );
    }

    const running = status.corriendo;
    const hasData = status.ventanas.length > 0 || status.evaluaciones.length > 0;
    const alerts = alertsOf(status.ventanas.at(-1));
    const wanted = tab ?? (running || hasData ? 'corrida' : 'nueva');
    const current = wanted === 'nueva' && running ? 'corrida' : wanted;

    return (
        <main className="report-page">
            <header className="report-head">
                <h1><Icon name="brain" size={24} />Entrenamiento</h1>
                <SystemChips system={system} />
            </header>

            {error && <Notice tone="danger">{error}</Notice>}
            {notice && <Notice tone="success">{notice}</Notice>}

            <StatusBar
                status={status}
                eta={eta}
                elapsed={elapsed}
                busy={busy}
                onStop={handleStop}
                onDelete={handleDelete}
            />
            {status.args && <RunArgs args={status.args} />}
            {alerts.map((text) => <Notice key={text} tone="danger">{text}</Notice>)}

            <nav className="tabs" role="tablist" aria-label="Secciones del entrenamiento">
                {TABS.map(([key, text, icon]) => (
                    <button
                        key={key}
                        role="tab"
                        aria-selected={current === key}
                        className={`tab${current === key ? ' active' : ''}`}
                        disabled={key === 'nueva' && running}
                        onClick={() => setTab(key)}
                    >
                        <Icon name={icon} />
                        {text}
                    </button>
                ))}
            </nav>

            {current === 'corrida' && (
                <>
                    {status.args && <div className="report-grid"><RunPlan status={status} /></div>}
                    {hasData && <TrainingCharts windows={status.ventanas} evaluations={status.evaluaciones} />}
                    {status.consola.length > 0 && (
                        <details className="advanced">
                            <summary>Consola</summary>
                            <Console lines={status.consola} />
                        </details>
                    )}
                    {!status.args && !hasData && (
                        <Notice tone="info">Aún no hay datos de ninguna corrida. Configúrala en «Nueva corrida».</Notice>
                    )}
                </>
            )}

            {current === 'nueva' && (
                <SettingsForm
                    form={form}
                    models={models}
                    system={system}
                    status={status}
                    invalid={invalid}
                    busy={busy}
                    onChange={change}
                    onPreset={applyPreset}
                    onStart={handleStart}
                />
            )}

            {current === 'modelos' && (
                <div className="report-grid">
                    <ModelsTable
                        models={models}
                        locked={running}
                        busy={busy}
                        onApply={handleApply}
                        onDelete={handleRemoveModel}
                    />
                    <StrengthCard models={models} locked={running} />
                    <ComparisonCard models={models} locked={running} />
                    <PerformanceCard locked={running} onSaved={refreshSystem} />
                </div>
            )}

            {current === 'sistema' && (
                <div className="report-grid">
                    {system
                        ? (
                            <SystemCard
                                key={`${system.procesosElegidos}-${system.respaldos}`}
                                system={system}
                                running={running}
                                busy={busy}
                                onSave={saveSystem}
                            />
                        )
                        : <Notice tone="warning">No se pudo leer la información del equipo.</Notice>}
                </div>
            )}
        </main>
    );
};

export default Entrenamiento;