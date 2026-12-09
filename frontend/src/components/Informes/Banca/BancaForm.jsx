// frontend/src/components/Informes/Banca/BancaForm.jsx
import { useState } from 'react';
import Icon from '../../Icon/Icon';
import { Card } from '../charts';
import { parseBankrollForm, toBankrollForm } from '../../../utils/informes';

const Input = ({ label, value, invalid, hint, error, onChange }) => (
    <label className="field">
        <span className="label">{label}</span>
        <input
            value={value}
            inputMode="decimal"
            aria-invalid={invalid}
            className={invalid ? 'invalid' : undefined}
            onChange={(e) => onChange(e.target.value)}
        />
        <span className={`hint${invalid ? ' error' : ''}`}>{invalid ? error : hint}</span>
    </label>
);

/**
 * Lo que escribes tú. Las monedas vienen ya actualizadas con tus partidas
 * terminadas: guardarlas sin tocarlas conserva la cuenta; cambiarlas
 * (compras, regalos...) la empieza de nuevo desde ese número.
 */
const BancaForm = ({ settings, saving, error, onSave }) => {
    const [form, setForm] = useState(() => toBankrollForm(settings));
    const { errors, body } = parseBankrollForm(form);
    const invalid = Object.values(errors).some(Boolean);
    const change = (key) => (value) => setForm((current) => ({ ...current, [key]: value }));

    return (
        <Card
            wide
            title="Tus datos"
            hint="Tus monedas se actualizan solas al terminar cada partida con bote. Corrígelas solo si cambian por otra razón (compras, regalos…) y pulsa Guardar."
        >
            <div className="bankroll-form">
                <Input
                    label="Mis monedas ahora"
                    value={form.coins}
                    invalid={errors.coins}
                    hint="p. ej. 8391600 o 8.4M"
                    error="Escribe una cantidad: 8391600, 500k o 2.5M."
                    onChange={change('coins')}
                />
                <Input
                    label="Botes de la app"
                    value={form.stakes}
                    invalid={errors.stakes}
                    hint="Separados por espacios: 500 2k 10k 1M"
                    error="Al menos un bote, todos mayores que 0."
                    onChange={change('stakes')}
                />
            </div>
            <label className="toggle">
                <input
                    type="checkbox"
                    checked={form.noGems}
                    onChange={(e) => change('noGems')(e.target.checked)}
                />
                Voy a jugar sin gemas (solo cuentan las partidas en las que no rotaste)
            </label>
            <div className="bankroll-actions">
                <button className="primary" disabled={saving || invalid} onClick={() => onSave(body)}>
                    <Icon name={saving ? 'loader' : 'save'} spin={saving} />
                    {saving ? 'Guardando…' : 'Guardar'}
                </button>
                {error && <span className="hint error">{error}</span>}
            </div>
        </Card>
    );
};

export default BancaForm;