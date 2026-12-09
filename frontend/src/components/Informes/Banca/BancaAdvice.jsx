// frontend/src/components/Informes/Banca/BancaAdvice.jsx
import Icon from '../../Icon/Icon';
import { Notice } from '../../ui/Feedback';
import { Card, Empty, Kpi } from '../charts';
import { coins, hour, money, pct, stakeLabel, when } from '../../../utils/informes';
import { durationText } from '../../../utils/tiempo';
import { MY_SEAT, RIVAL_SEAT } from '../../../constants/gameConstants';

/** Estados de la disciplina en los que se puede jugar: ahí el mínimo del día añade su información. */
const PLAYING = new Set(['jugar', 'subir', 'bajar']);

/** [valor, tono, texto] según el plan de Kelly, cuando la disciplina no frena nada. */
const planVerdict = (data) => {
    const { veredicto, botes, subir, ajustes, simulacion, metodo, gemas } = data;
    const games = data.global.ganadas + data.global.perdidas;
    if (veredicto === 'jugar') {
        const rec = botes.find((r) => r.estado === 'recomendado');
        return [
            `Juega botes de ${stakeLabel(rec.bote)}`,
            'brand',
            `Arriesgas ${pct(rec.fraccion)} por partida · ruina ${pct(rec.ruina)} en ${simulacion.partidas}`,
        ];
    }
    if (veredicto === 'prueba') {
        const trial = botes.find((r) => r.estado === 'prueba');
        return [
            `Prueba con botes de ${stakeLabel(trial.bote)}`,
            'brand',
            `Sin partidas${gemas ? '' : ' sin rotar'} aún: máximo ${pct(metodo.prueba, 0)} de tus monedas`,
        ];
    }
    if (veredicto === 'faltan_monedas') {
        return [
            'Aún no juegues',
            'bad',
            `Primer bote rentable: ${stakeLabel(subir.bote)} · te faltan ${coins(subir.banca - ajustes.monedas)}`,
        ];
    }
    if (veredicto === 'vetado') {
        return ['Aún no juegues', 'bad', 'Tus botes con ventaja están vetados por ahora'];
    }
    return [
        'No juegues por monedas',
        'bad',
        games ? 'Aún no demuestras ganar más de la mitad' : 'Aún no hay partidas',
    ];
};

const nextStake = (d) => (d.bote == null ? '' : ` · luego ${stakeLabel(d.bote)}`);

/** [valor, tono, texto]: los frenos de sesión mandan; si no frenan nada, decide el plan. */
const disciplineVerdict = (data) => {
    const d = data.disciplina;
    switch (d.estado) {
        case 'cerrar_pendiente': {
            const stale = d.pendientes.filter((p) => !p.enCurso).length;
            return [
                'Cierra lo pendiente',
                'bad',
                `${stale} ${stale === 1 ? 'partida' : 'partidas'} con bote sin resultado`,
            ];
        }
        case 'parar_hoy':
            return [
                'Para: stop-loss',
                'bad',
                `Vuelve en ${durationText(d.esperaMinutos * 60)} (${hour(d.esperaHasta)})${nextStake(d)}`,
            ];
        case 'pausa':
            return [
                `Pausa de ${durationText(d.esperaMinutos * 60)}`,
                'bad',
                `${d.reglas.racha} derrotas seguidas · hasta las ${hour(d.esperaHasta)}${nextStake(d)}`,
            ];
        case 'bajar':
            return [`Baja a botes de ${stakeLabel(d.bote)}`, 'brand', `Venías jugando ${stakeLabel(d.anterior)}`];
        case 'subir':
            return [`Sube a botes de ${stakeLabel(d.bote)}`, 'brand', `Venías jugando ${stakeLabel(d.anterior)}`];
        default:
            return planVerdict(data);
    }
};

/** Lo que falta del mínimo de hoy, en monedas y en partidas ("" si no falta nada). */
const missingText = (day) => {
    const parts = [];
    if (!day.metaCumplida) parts.push(coins(day.faltanMonedas));
    if (!day.partidasCumplidas) parts.push(`${day.faltanPartidas} ${day.faltanPartidas === 1 ? 'partida' : 'partidas'}`);
    return parts.join(' y ');
};

/** Si se puede jugar, el mínimo del día dice cuánto falta o que ya está cumplido (nunca detiene). */
const withDay = (data, verdict) => {
    const d = data.disciplina;
    const day = d.dia;
    if (!day || !PLAYING.has(d.estado)) return verdict;
    const [value, tone, sub] = verdict;
    if (day.estado === 'cumplida') {
        return ['Mínimo cumplido: puedes seguir', 'good', `${money(day.balanceHoy)} hoy · ${value.toLowerCase()}`];
    }
    return [value, tone, `Faltan ${missingText(day)} para el mínimo de hoy · ${sub}`];
};

const VERDICT_ICON = { bad: 'alert', good: 'trophy' };

/** La respuesta en una frase: qué hacer ahora. */
export const Verdict = ({ data }) => {
    const [value, tone, sub] = withDay(data, disciplineVerdict(data));
    return (
        <Kpi
            icon={VERDICT_ICON[tone] ?? 'target'}
            label={data.gemas ? 'Qué hacer ahora' : 'Qué hacer ahora · sin gemas'}
            value={value}
            tone={tone}
            sub={sub}
        />
    );
};

const victories = (n) => `${n} ${n === 1 ? 'victoria neta' : 'victorias netas'}`;

/** [tono del aviso, icono, texto] del mínimo de hoy. Nunca dice que pares. */
const dayStatus = (day) => {
    if (day.estado === 'cumplida') {
        const extra = day.extra > 0 ? ` (${coins(day.extra)} por encima)` : '';
        return [
            'success',
            'check-circle',
            `Mínimo cumplido: ${money(day.balanceHoy)}${extra} en ${day.partidasHoy} partidas. `
            + 'Puedes seguir jugando todo lo que quieras: lo que ganes de más suma.',
        ];
    }
    const coinsPart = day.metaCumplida
        ? 'El monto ya está'
        : `Te faltan ${coins(day.faltanMonedas)} (≈ ${victories(day.faltanVictorias)} a ${stakeLabel(day.bote)})`;
    const gamesPart = day.partidasCumplidas
        ? 'las partidas mínimas ya están'
        : `${day.faltanPartidas} ${day.faltanPartidas === 1 ? 'partida' : 'partidas'} para el mínimo`;
    const losing = day.balanceHoy < 0 ? ' Vas en negativo: sigue con el mismo bote, no lo subas para recuperar.' : '';
    return ['info', 'target', `${coinsPart} y ${gamesPart}. Sigue jugando.${losing}`];
};

const DAY_HINT = 'El día va de 00:00 a 23:59. El mínimo es una meta, no una obligación de parar: un monto y unas '
    + 'partidas mínimas que salen de tu ventaja y de tu día habitual, con el bote que te alcanza a las 00:00. '
    + 'Solo cuentan las partidas con bote. Al cumplirlo puedes seguir jugando todo lo que quieras. '
    + 'Lo único que te detiene es el stop-loss y la pausa por racha.';

/** Mínimo del día: monto y partidas a conseguir. Es solo una meta; se reinicia a medianoche. */
export const DayPlan = ({ data }) => {
    const day = data.disciplina.dia;

    if (!day) {
        return (
            <Card wide title="Mínimo del día" hint={DAY_HINT}>
                <Empty>Sin mínimo: con tus monedas de hoy no hay un bote con ventaja demostrada que te alcance.</Empty>
            </Card>
        );
    }

    const [tone, icon, text] = dayStatus(day);
    const progress = Math.min(day.meta, Math.max(0, day.balanceHoy));
    let balanceTone;
    if (day.balanceHoy > 0) balanceTone = 'good';
    else if (day.balanceHoy < 0) balanceTone = 'bad';
    const basis = day.diasMedidos
        ? `mediana de tus últimos ${day.diasMedidos} ${day.diasMedidos === 1 ? 'día' : 'días'}`
        : 'supuesto: aún sin días previos';

    return (
        <Card wide title="Mínimo del día" hint={DAY_HINT}>
            <Notice tone={tone} icon={icon}>{text}</Notice>
            <div className="kpi-grid compact">
                <Kpi
                    icon="target"
                    label="Monto mínimo"
                    value={`+${coins(day.meta)}`}
                    tone={day.metaCumplida ? 'good' : 'brand'}
                    sub={`+${pct(day.crecimiento, 2)} sobre ${coins(day.monedasInicio)} a las 00:00`}
                />
                <Kpi
                    label="Llevas hoy"
                    value={money(day.balanceHoy)}
                    tone={balanceTone}
                    sub={day.metaCumplida ? `${coins(day.extra)} por encima del mínimo` : `faltan ${coins(day.faltanMonedas)}`}
                />
                <Kpi
                    label="Partidas con bote"
                    value={`${day.partidasHoy}/${day.partidasMinimas}`}
                    tone={day.partidasCumplidas ? 'good' : undefined}
                    sub={day.partidasCumplidas ? `mínimo hecho · ${basis}` : `faltan ${day.faltanPartidas} · ${basis}`}
                />
                <Kpi label="Bote del mínimo" value={stakeLabel(day.bote)} sub={`p estimada ${pct(day.p)}`} />
            </div>
            <progress className="progress" max={day.meta} value={progress} aria-label="Progreso del monto mínimo" />
            <div className="chip-row">
                <span className="chip"><Icon name="clock" size={12} />Se reinicia a las 00:00</span>
                {day.sinBoteHoy > 0 && (
                    <span
                        className="chip warning"
                        title="No mueven tus monedas. Si alguna sí tenía bote, corrige tus monedas en «Tus datos»."
                    >
                        <Icon name="alert" size={12} />
                        {day.sinBoteHoy} sin bote hoy: no cuentan
                    </span>
                )}
                <span className="chip info">Día en positivo: {pct(day.probPositivo, 0)}</span>
                <span className="chip brand">
                    <Icon name="trend-up" size={12} />
                    En {day.proyeccionDias} días a este ritmo: {coins(day.proyeccion)}
                </span>
            </div>
        </Card>
    );
};

// tipo de motivo (backend) -> [icono, texto]
const REASONS = {
    perdida_sesion: ['trend-down', (r, rules) => `Perdiste ${coins(r.perdido)} (límite ${coins(r.limite)}). Descansa ${rules.descansoHoras} h.`],
    racha: ['clock', (r, rules) => `${r.derrotas} derrotas seguidas. Pausa de ${rules.pausaMinutos} min.`],
    tope: ['arrow-down', (r) => `Tras ${r.derrotas} derrotas, solo botes menores que ${stakeLabel(r.bote)}.`],
    banca: ['coins', (r) => `${coins(r.monedas)} no alcanza para ${stakeLabel(r.bote)}${r.necesita != null ? ` (pide ${coins(r.necesita)})` : ''}.`],
    veto: ['stop', (r) => `${stakeLabel(r.bote)} vetado hasta ${when(r.hasta)} (${r.ganadas}-${r.perdidas}).`],
};

/** Partidas con bote sin resultado: se cierran aquí como abandono, con quien se quedó como ganador. */
const Pending = ({ items, busy, onClose }) => (
    <ul className="bankroll-moves">
        {items.map((p) => (
            <li key={p.partida}>
                <Icon name={p.enCurso ? 'clock' : 'alert'} />
                <span>
                    Bote de <b>{stakeLabel(p.bote)}</b> · {when(p.ultima)}{p.enCurso && ' · en curso'}
                </span>
                {!p.enCurso && (
                    <span className="bankroll-close">
                        <button className="ghost" disabled={busy} onClick={() => onClose(p.partida, MY_SEAT)}>Gané yo</button>
                        <button className="ghost" disabled={busy} onClick={() => onClose(p.partida, RIVAL_SEAT)}>Ganó el rival</button>
                    </span>
                )}
            </li>
        ))}
    </ul>
);

/** Por qué la disciplina dice lo que dice: partidas pendientes, motivos y la sesión en curso. */
export const Discipline = ({ data, busy, error, onClose }) => {
    const d = data.disciplina;
    const rules = d.reglas;
    const reasons = d.motivos.filter((r) => r.tipo !== 'pendiente');
    const s = d.sesion;
    const nothing = !reasons.length && !d.pendientes.length;
    return (
        <Card
            title="Por qué"
            hint={`Reglas: ${rules.racha} derrotas seguidas → pausa de ${rules.pausaMinutos} min y solo botes menores · perder el ${pct(rules.stopLoss, 0)} de la sesión → ${rules.descansoHoras} h sin jugar · un bote con ${rules.vetoPartidas}+ partidas y P(ganar < ½) ≥ ${pct(rules.vetoProbabilidad, 0)} se veta ${rules.vetoDias} días · sesión = partidas a menos de ${rules.sesionHoras} h. El mínimo del día nunca te detiene.`}
        >
            {d.pendientes.length > 0 && (
                <>
                    <span className="label">Sin cerrar</span>
                    <Pending items={d.pendientes} busy={busy} onClose={onClose} />
                    {error && <p className="hint error">{error}</p>}
                </>
            )}
            {reasons.length > 0 && (
                <ul className="bankroll-moves">
                    {reasons.map((r, i) => {
                        const [icon, text] = REASONS[r.tipo] ?? ['info', () => r.tipo];
                        return (
                            <li key={`${r.tipo}-${r.bote ?? i}`}>
                                <Icon name={icon} />
                                <span>{text(r, rules)}</span>
                            </li>
                        );
                    })}
                </ul>
            )}
            {nothing && (
                <div className="chip-row">
                    <span className="chip success"><Icon name="check-circle" size={12} />Nada te frena</span>
                </div>
            )}
            {s && (
                <div className="chip-row">
                    <span className="chip">{s.ganadas}-{s.perdidas} en la sesión</span>
                    <span className={`chip ${s.balance >= 0 ? 'success' : 'danger'}`}>
                        <Icon name={s.balance >= 0 ? 'trend-up' : 'trend-down'} size={12} />
                        {money(s.balance)}
                    </span>
                    {s.racha > 0 && <span className="chip danger">{s.racha} derrotas seguidas</span>}
                </div>
            )}
        </Card>
    );
};

/** Cuándo subir de bote y cuándo bajar. */
export const Moves = ({ data }) => {
    const { subir, bajar, recomendado, prueba } = data;
    let upText = 'No hay un bote más alto con ventaja demostrada.';
    if (recomendado == null) {
        upText = prueba != null
            ? 'Juega el bote de prueba para ver cuándo subir.'
            : 'No juegues por monedas hasta tener ventaja.';
    }
    return (
        <Card title="Cuándo subir o bajar" hint="Revísalo tras cada partida: tus monedas y tu p cambian con cada resultado.">
            <ul className="bankroll-moves">
                <li>
                    <Icon name="arrow-up" />
                    <span>
                        {subir
                            ? <>{recomendado == null ? 'Empieza con' : 'Sube a'} <b>{stakeLabel(subir.bote)}</b> con <b>{coins(subir.banca)}</b>.</>
                            : upText}
                    </span>
                </li>
                {bajar && (
                    <li>
                        <Icon name="arrow-down" />
                        <span>
                            {bajar.bote == null ? 'Deja de jugar' : <>Baja a <b>{stakeLabel(bajar.bote)}</b></>} por debajo de <b>{coins(bajar.umbral)}</b>.
                        </span>
                    </li>
                )}
            </ul>
        </Card>
    );
};