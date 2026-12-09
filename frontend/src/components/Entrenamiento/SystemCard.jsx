// frontend/src/components/Entrenamiento/SystemCard.jsx
import { useState } from 'react';
import Icon from '../Icon/Icon';
import { Card } from '../Informes/charts';

const MAX_BACKUPS = 50; // el mismo límite que ajustes.MAX_BACKUPS en el backend

// origen del número de procesos (paralelo.source()) -> texto
const ORIGIN = {
    elegido: 'elegido aquí',
    forzado: 'forzado con PARCHIS_PROCESOS',
    medido: 'el mejor del barrido de rendimiento',
    hilos: 'todos los hilos del contenedor',
};

/**
 * Recursos del equipo: cuántos procesos usa TODO (entrenamiento, estadísticas, informes lentos,
 * consejo de la web) y cuántos respaldos de modelos se conservan. Vacío = automático.
 * Se vuelve a crear con `key` cuando cambian los ajustes guardados.
 * Los núcleos y la RAM ya salen en la cabecera de Entrenamiento: aquí no se repiten.
 */
const SystemCard = ({ system, running, busy, onSave }) => {
    const [processes, setProcesses] = useState(system.procesosElegidos == null ? '' : String(system.procesosElegidos));
    const [backups, setBackups] = useState(String(system.respaldos));
    const max = system.procesosMax;
    const count = processes.trim() === '' ? null : Number(processes);
    const processesBad = count !== null && (!Number.isInteger(count) || count < 1 || count > max);
    const backupsCount = Number(backups);
    const backupsBad = backups.trim() === '' || !Number.isInteger(backupsCount) || backupsCount < 1 || backupsCount > MAX_BACKUPS;
    const effective = count ?? system.procesos;
    const smtExtra = Math.max(0, Math.min(effective, system.nucleosLogicos) - system.nucleosFisicos);
    const presets = [
        ['Automático', ''],
        [`${system.nucleosFisicos} núcleos físicos`, String(system.nucleosFisicos)],
        [`${max} hilos`, String(max)],
    ];
    const autoText = system.origenProcesos === 'elegido' ? 'lo decide el backend' : ORIGIN[system.origenProcesos];
    const processesTitle = `Vacío = automático (${autoText}).`
        + (smtExtra > 0 ? ` Los ${smtExtra} hilos por encima de los núcleos físicos rinden ~${Math.round(system.rendimientoSMT * 100)}% de un núcleo.` : '');

    return (
        <Card
            wide
            title="Recursos del equipo"
            hint="El número de procesos vale para todo: entrenamiento, informes lentos, calibraciones y el consejo de la web."
        >
            <div className="chip-row">
                <span className="chip brand">Ahora: {system.procesos} procesos ({ORIGIN[system.origenProcesos] ?? system.origenProcesos})</span>
                {running && <span className="chip info">Entrenando: mantiene sus procesos</span>}
            </div>

            <div className="train-grid">
                <div className="field" title={processesTitle}>
                    <label className="label" htmlFor="system-processes">Procesos (1 a {max})</label>
                    <input
                        id="system-processes"
                        value={processes}
                        inputMode="numeric"
                        placeholder="Automático"
                        aria-invalid={processesBad}
                        className={processesBad ? 'invalid' : undefined}
                        onChange={(e) => setProcesses(e.target.value)}
                    />
                    <div className="preset-row" role="group" aria-label="Valores rápidos de procesos">
                        {presets.map(([label, value]) => (
                            <button
                                key={label}
                                type="button"
                                className={`preset-btn${processes === value ? ' active' : ''}`}
                                onClick={() => setProcesses(value)}
                            >
                                {label}
                            </button>
                        ))}
                    </div>
                    {processesBad && <span className="hint error">Un entero entre 1 y {max}.</span>}
                </div>
                <div className="field" title="Copias del modelo en uso que se guardan al aplicar otro (las más antiguas se borran)">
                    <label className="label" htmlFor="system-backups">Respaldos que se conservan</label>
                    <input
                        id="system-backups"
                        value={backups}
                        inputMode="numeric"
                        aria-invalid={backupsBad}
                        className={backupsBad ? 'invalid' : undefined}
                        onChange={(e) => setBackups(e.target.value)}
                    />
                    {backupsBad && <span className="hint error">Un entero entre 1 y {MAX_BACKUPS}.</span>}
                </div>
            </div>

            <div className="train-actions">
                <button
                    className="primary"
                    disabled={busy || processesBad || backupsBad}
                    onClick={() => onSave({ procesos: count, respaldos: backupsCount })}
                >
                    <Icon name="save" />
                    Guardar
                </button>
            </div>
        </Card>
    );
};

export default SystemCard;