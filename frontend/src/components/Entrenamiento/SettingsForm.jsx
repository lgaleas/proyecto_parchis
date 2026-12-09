// frontend/src/components/Entrenamiento/SettingsForm.jsx
import Icon from '../Icon/Icon';
import { Notice } from '../ui/Feedback';
import { Card } from '../Informes/charts';
import { durationText, finishText } from '../../utils/tiempo';
import {
    ADVANCED_KEYS, BASIC_KEYS, NUMBERS, destinationProblem, estimateRun, initialForm, warningsOf,
} from '../../utils/entrenamiento';
import { DEPTHS, DEVICES, PRESETS, STRATEGIES } from './constants';

// De dónde sale el número de procesos del backend (paralelo.source())
const PROCESS_ORIGIN = {
    elegido: 'el que elegiste en la pestaña Sistema',
    forzado: 'forzado con PARCHIS_PROCESOS',
    medido: 'el mejor del barrido de rendimiento',
    hilos: 'todos los hilos del contenedor',
};

const processesHint = (system) => {
    const count = system?.procesos;
    if (!count) return undefined;
    const origin = PROCESS_ORIGIN[system.origenProcesos] ?? 'lo que decide el backend';
    return `Vacío = ${count} (${origin}). Hay ${system.nucleosLogicos} hilos: más procesos no suman.`;
};

const sourceLabel = (model) => {
    let text = model.ruta;
    if (model.enUso) text += ' (en uso)';
    if (model.tipo === 'trabajo') text += ' (copia de trabajo de una corrida)';
    if (model.oculta) text += ` · ${model.oculta}`;
    return text;
};

/** La ayuda del campo va en el tooltip; el texto solo aparece si hay un error. */
const NumberField = ({ name, form, invalid, disabled = false, hint, placeholder, onChange }) => {
    const spec = NUMBERS[name];
    return (
        <label className="field" title={hint ?? spec.hint}>
            <span className="label">{spec.label}</span>
            <input
                value={form[name]}
                inputMode="decimal"
                placeholder={placeholder ?? (spec.optional ? 'opcional' : undefined)}
                aria-invalid={invalid}
                className={invalid ? 'invalid' : undefined}
                disabled={disabled}
                onChange={(e) => onChange(name, e.target.value)}
            />
            {invalid && <span className="hint error">Valor no válido</span>}
        </label>
    );
};

const DepthPicker = ({ value, onChange }) => (
    <div className="field field-wide">
        <span className="label">Profundidad de evaluación</span>
        <div className="segmented depth-picker" role="group" aria-label="Profundidad de evaluación">
            {DEPTHS.map(([depth, label, description]) => (
                <button
                    key={depth}
                    type="button"
                    title={description}
                    className={depth === value ? 'active' : undefined}
                    aria-pressed={depth === value}
                    onClick={() => onChange('profundidad', depth)}
                >
                    {label}
                </button>
            ))}
        </div>
    </div>
);

const Estimate = ({ estimate }) => {
    if (!estimate) return null;
    return (
        <div className="estimate">
            <span className="label">Duración estimada{estimate.rough ? ' (aprox.)' : ''}</span>
            <p>
                <Icon name="clock" /> <b>~{durationText(estimate.seconds)}</b> · termina hacia las <b>{finishText(estimate.seconds)}</b>
            </p>
        </div>
    );
};

const PresetRow = ({ label, items, onPick }) => (
    <div className="field">
        <span className="label">{label}</span>
        <div className="preset-row" role="group" aria-label={label}>
            {items.map(([name, description, values, needsSource]) => (
                <button
                    key={name}
                    type="button"
                    className="preset-btn"
                    title={description}
                    onClick={() => onPick(values, needsSource)}
                >
                    {name}
                </button>
            ))}
        </div>
    </div>
);

const SettingsForm = ({ form, models, system, status, invalid, busy, onChange, onPreset, onStart }) => {
    const destination = form.modelo.trim();
    const problem = destinationProblem(destination, form.desde, models);
    const usable = models.filter((m) => m.compatible);
    const inUse = models.find((m) => m.enUso && m.compatible);
    const source = models.find((m) => m.ruta === form.desde);
    const continuing = form.desde !== '' && form.desde === destination;
    const canOverwrite = source?.tipo === 'candidato';
    const recommended = system?.procesos;
    const warnings = warningsOf(form, system);
    const estimate = invalid.length ? null : estimateRun(form, status, system);

    const pickStrategy = (values, needsSource) => {
        onPreset(needsSource && !form.desde && inUse ? { ...values, desde: inUse.ruta } : values);
    };
    const toggleOverwrite = (checked) => onChange('modelo', checked ? form.desde : initialForm(models).modelo);

    return (
        <Card
            wide
            title="Nueva corrida"
            hint="Se entrena sobre una copia en models/_trabajo/: el modelo de la web nunca se toca. Después, «Aplicar a la web» en Modelos."
        >
            <div className="train-form">
                <PresetRow label="Estrategia" items={STRATEGIES} onPick={pickStrategy} />
                <PresetRow label="Perfil" items={PRESETS} onPick={(values) => onPreset(values)} />

                <div className="train-grid">
                    <label className="field">
                        <span className="label">Parte de</span>
                        <select value={form.desde} onChange={(e) => onChange('desde', e.target.value)}>
                            <option value="">Red nueva (desde cero)</option>
                            {usable.map((m) => <option key={m.ruta} value={m.ruta}>{sourceLabel(m)}</option>)}
                        </select>
                    </label>
                    <label className="field">
                        <span className="label">Guardar como</span>
                        <input
                            value={form.modelo}
                            list="train-models"
                            aria-invalid={invalid.includes('modelo') || Boolean(problem)}
                            className={invalid.includes('modelo') || problem ? 'invalid' : undefined}
                            onChange={(e) => onChange('modelo', e.target.value)}
                        />
                        <datalist id="train-models">
                            {models.filter((m) => m.tipo === 'candidato').map((m) => <option key={m.ruta} value={m.ruta} />)}
                        </datalist>
                        {problem && <span className="hint error">{problem}</span>}
                    </label>
                    <label className="field">
                        <span className="label">Función de pérdida</span>
                        <select value={form.perdida} onChange={(e) => onChange('perdida', e.target.value)}>
                            <option value="bce">BCE sobre logits (recomendada)</option>
                            <option value="mse">MSE</option>
                        </select>
                    </label>
                    <label className="field">
                        <span className="label">Dispositivo</span>
                        <select value={form.dispositivo} onChange={(e) => onChange('dispositivo', e.target.value)}>
                            {DEVICES.map(([value, label]) => (
                                <option key={value} value={value} disabled={value === 'cuda' && system && !system.gpu}>
                                    {label}
                                </option>
                            ))}
                        </select>
                    </label>
                </div>

                <label
                    className="toggle"
                    title={canOverwrite
                        ? 'Al terminar sustituye al modelo de partida (con respaldo)'
                        : 'Solo disponible con un candidato como punto de partida'}
                >
                    <input
                        type="checkbox"
                        checked={continuing}
                        disabled={!canOverwrite}
                        onChange={(e) => toggleOverwrite(e.target.checked)}
                    />
                    Continuar este mismo archivo
                </label>

                <DepthPicker value={form.profundidad} onChange={onChange} />

                <div className="train-grid">
                    {BASIC_KEYS.map((key) => (
                        <NumberField
                            key={key}
                            name={key}
                            form={form}
                            invalid={invalid.includes(key)}
                            placeholder={key === 'procesos' && recommended ? String(recommended) : undefined}
                            hint={key === 'procesos' ? processesHint(system) : undefined}
                            onChange={onChange}
                        />
                    ))}
                </div>

                <details className="advanced">
                    <summary>Opciones avanzadas</summary>
                    <div className="train-grid">
                        {ADVANCED_KEYS.map((key) => (
                            <NumberField
                                key={key}
                                name={key}
                                form={form}
                                invalid={invalid.includes(key)}
                                disabled={key === 'oculta' && form.desde !== ''}
                                onChange={onChange}
                            />
                        ))}
                    </div>
                </details>

                {warnings.map((text) => <Notice key={text} tone="warning">{text}</Notice>)}

                <Estimate estimate={estimate} />

                <div className="train-actions">
                    <button className="primary" disabled={busy || Boolean(problem) || invalid.length > 0} onClick={onStart}>
                        <Icon name="play" />
                        Entrenar
                    </button>
                    {invalid.length > 0 && <span className="hint error">Revisa los campos marcados.</span>}
                </div>
            </div>
        </Card>
    );
};

export default SettingsForm;