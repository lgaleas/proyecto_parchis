// frontend/src/components/Informes/Informes.jsx
import { useState } from 'react';
import './Informes.css';
import { useStats } from '../../hooks/useStats';
import { useShortcuts } from '../../hooks/useShortcuts';
import { useCopy } from '../../hooks/useCopy';
import { MEASURE } from '../../utils/informes';
import { buildReport } from '../../utils/reportText';
import Icon from '../Icon/Icon';
import { Loading, Notice } from '../ui/Feedback';
import Resumen from './Resumen';
import Dados from './Dados';
import Juego from './Juego';
import Partidas from './Partidas';
import Banca from './Banca';
import PartidaDetalle from './PartidaDetalle';

// [clave, título, necesita la red, icono, se abre sin partidas]
const TABS = [
    ['resumen', 'Resumen', false, 'chart', true],
    ['dados', 'Dados', false, 'dice', false],
    ['juego', 'Suerte y nivel', true, 'target', false],
    ['partidas', 'Partidas y botes', false, 'clipboard', false],
    ['banca', 'Banca', false, 'coins', true],
];
const SECTIONS = { resumen: Resumen, dados: Dados, juego: Juego, partidas: Partidas, banca: Banca };

// estado -> [tono, etiqueta, icono]
const STATUS = {
    [MEASURE.OK]: ['success', 'Al día', 'check-circle'],
    [MEASURE.STALE]: ['warning', 'Desactualizado', 'alert'],
    [MEASURE.RUNNING]: ['info', 'Midiendo', 'loader'],
};

// estado del copiado -> [icono, texto]
const COPY = {
    idle: ['clipboard', 'Copiar reporte'],
    copied: ['check', 'Copiado'],
    error: ['alert', 'No se pudo copiar'],
};

/** Copia todo el reporte de un clic; solo disponible con el reporte completo (todo medido). */
const CopyButton = ({ ready, status, onCopy }) => {
    const [icon, text] = COPY[status];
    return (
        <button
            className="ghost"
            disabled={!ready}
            onClick={onCopy}
            title={ready
                ? 'Copia todo el reporte al portapapeles'
                : 'Disponible cuando todas las partidas estén medidas con la IA'}
        >
            <Icon name={icon} />
            {text}
        </button>
    );
};

/** Franja de estado de lo lento: estado, cuántas partidas van medidas y los botones. */
const MeasureBar = ({ measure, counts, busy, error, copyStatus, onUpdate, onCopy }) => {
    if (measure === MEASURE.NONE) {
        return <Notice tone="warning">Sin modelo cargado: solo dados y resultados.</Notice>;
    }
    const [tone, label, icon] = STATUS[measure];
    const running = measure === MEASURE.RUNNING;
    return (
        <section className={`measure-bar ${tone}`} aria-live="polite">
            <span className={`chip ${tone}`}>
                <Icon name={icon} size={12} spin={running} />
                {label}
            </span>
            <p className="measure-text">{counts.medidas} de {counts.total} partidas medidas con la IA</p>
            {measure !== MEASURE.OK && (
                <button className="primary" disabled={busy} onClick={onUpdate}>
                    <Icon name="rotate" spin={running} />
                    {running ? 'Midiendo…' : 'Actualizar'}
                </button>
            )}
            <CopyButton ready={measure === MEASURE.OK} status={copyStatus} onCopy={onCopy} />
            {running && counts.total > 0 && (
                <progress className="progress" max={counts.total} value={counts.medidas} />
            )}
            {error && <p className="hint error">No se pudo medir: {error}</p>}
        </section>
    );
};

/**
 * Pantalla de estadísticas. Lo que aparece al abrir es rápido; lo que
 * necesita la IA solo se mide al pulsar «Actualizar». Tocar una partida en
 * cualquier gráfico o tabla abre su repetición y su análisis. Resumen (con
 * tu registro de la app) y Banca se abren aunque aún no haya partidas.
 */
const Informes = () => {
    const [incomplete, setIncomplete] = useState(false);
    const [tab, setTab] = useState(TABS[0][0]);
    const [selected, setSelected] = useState(null);
    const { data, loading, error, measure, busy, progress, updateError, update, refresh } = useStats(incomplete);
    const copier = useCopy();

    useShortcuts((key) => {
        if (key !== 'Escape' || !selected) return false;
        setSelected(null);
        return true;
    });

    const copyReport = () => {
        if (data && measure === MEASURE.OK) copier.copy(buildReport(data, incomplete));
    };

    const Section = SECTIONS[tab];
    const hasGames = data?.resumen.partidas > 0;
    const opensEmpty = TABS.find(([key]) => key === tab)[4];

    return (
        <main className="report-page">
            <header className="report-head">
                <h1><Icon name="chart" size={24} />Estadísticas</h1>
                <label className="toggle">
                    <input type="checkbox" checked={incomplete} onChange={(e) => setIncomplete(e.target.checked)} />
                    Incluir incompletas
                </label>
            </header>

            {error && <Notice tone="danger">{error}</Notice>}
            {loading && <Loading />}

            {data && (
                <>
                    {hasGames && (
                        <MeasureBar
                            measure={measure}
                            counts={progress ?? data.medicion}
                            busy={busy}
                            error={updateError}
                            copyStatus={copier.status}
                            onUpdate={update}
                            onCopy={copyReport}
                        />
                    )}
                    <nav className="tabs" role="tablist" aria-label="Secciones de las estadísticas">
                        {TABS.map(([key, text, needsModel, icon]) => (
                            <button
                                key={key}
                                role="tab"
                                aria-selected={tab === key}
                                className={`tab${tab === key ? ' active' : ''}`}
                                onClick={() => setTab(key)}
                            >
                                <Icon name={icon} />
                                {text}
                                {needsModel && measure === MEASURE.RUNNING && <Icon name="loader" size={12} spin />}
                            </button>
                        ))}
                    </nav>
                    {hasGames || opensEmpty ? (
                        <Section data={data} measure={measure} onPick={setSelected} onRefresh={refresh} />
                    ) : (
                        <Notice tone="info">
                            Aún no hay partidas {incomplete ? 'guardadas' : 'terminadas'}. Juega una o escribe tu registro en «Resumen».
                        </Notice>
                    )}
                </>
            )}

            {selected && (
                <PartidaDetalle
                    id={selected}
                    summary={data?.partidas.find((g) => g.id === selected)}
                    onClose={() => setSelected(null)}
                />
            )}
        </main>
    );
};

export default Informes;