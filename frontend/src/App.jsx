// frontend/src/App.jsx
import { useState } from 'react';
import './App.css';
import TableroParchis from './components/TableroParchis';
import Informes from './components/Informes/Informes';
import Entrenamiento from './components/Entrenamiento/Entrenamiento';
import Icon from './components/Icon/Icon';
import { useTrainingPulse } from './hooks/useTrainingPulse';
import { pct } from './utils/informes';
import { durationText } from './utils/tiempo';

// [clave, texto, icono]
const VIEWS = [
    ['partida', 'Partida', 'dice'],
    ['informes', 'Estadísticas', 'chart'],
    ['entrenamiento', 'Entrenamiento', 'brain'],
];

const pulsePct = (share) => (share == null ? '' : pct(Math.floor(share * 100) / 100, 0));

const trainingTitle = (pulse) => {
    const eta = pulse.eta == null ? '' : ` · quedan ~${durationText(pulse.eta)}`;
    return `La IA va más lenta mientras se entrena${eta}`;
};

/** Un único <nav>: en escritorio va en la cabecera y en móvil se fija abajo (ver App.css). */
const App = () => {
    const [view, setView] = useState(VIEWS[0][0]);
    const playing = view === 'partida';
    const trainingOpen = view === 'entrenamiento';
    const pulse = useTrainingPulse(!trainingOpen);
    const showTraining = pulse.running && !trainingOpen;

    return (
        <>
            <header className="app-bar">
                <span className="app-brand">
                    <Icon name="dice" size={20} />
                    Parchís <span className="app-brand-tag">IA</span>
                </span>
                <button
                    className={`train-pill${showTraining ? '' : ' idle'}`}
                    title={trainingTitle(pulse)}
                    onClick={() => setView('entrenamiento')}
                >
                    <Icon name="brain" size={12} />
                    Entrenando {pulsePct(pulse.progress)}
                </button>
                <nav className="tabs app-nav" role="tablist" aria-label="Vistas">
                    {VIEWS.map(([key, label, icon]) => {
                        const busy = key === 'entrenamiento' && pulse.running;
                        return (
                            <button
                                key={key}
                                role="tab"
                                aria-selected={view === key}
                                className={`tab${view === key ? ' active' : ''}`}
                                onClick={() => setView(key)}
                            >
                                <Icon name={icon} />
                                <span>{label}</span>
                                {busy && <span className="tab-badge">{pulsePct(pulse.progress)}</span>}
                            </button>
                        );
                    })}
                </nav>
            </header>
            <div hidden={!playing}>
                <TableroParchis active={playing} />
            </div>
            {view === 'informes' && <Informes />}
            {trainingOpen && <Entrenamiento onStatusChange={pulse.sync} />}
        </>
    );
};

export default App;