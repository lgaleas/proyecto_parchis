// frontend/src/utils/texts.js

import { META_STEP, MY_SEAT, SEAT_PREFIX } from '../constants/gameConstants';

/**
 * Textos siempre desde tu lado de la mesa: "tu ficha 2", "ficha rival 3".
 * Nada de R/Y ni de nombres de color internos del motor. Solo texto plano:
 * los iconos los ponen los componentes.
 */

const capitalize = (text) => text.charAt(0).toUpperCase() + text.slice(1);

/** 0.45234 -> "45.23%" (o con los decimales que se pidan). */
export const percent = (p, digits = 2) => `${(p * 100).toFixed(digits)}%`;

/**
 * Bote escrito a mano -> número. Acepta "1M", "500k", "2.5M", "2,5m",
 * "250000" y "1.000.000". null si está vacío o no se entiende.
 */
export const parseAmount = (text) => {
    let clean = (text ?? '').trim().toLowerCase().replace(/\s/g, '');
    if (!clean) return null;
    if (/^\d{1,3}([.,]\d{3})+$/.test(clean)) clean = clean.replace(/[.,]/g, ''); // separadores de miles
    const match = clean.replace(',', '.').match(/^(\d+(?:\.\d+)?)([km]?)$/);
    if (!match) return null;
    const factor = { '': 1, k: 1e3, m: 1e6 }[match[2]];
    return Math.round(Number(match[1]) * factor);
};

/**
 * Cantidad escrita a mano -> entero >= 0. Vacío = 0 (opcional).
 * null si no es un número entero.
 */
export const parseCount = (text) => {
    const clean = (text ?? '').trim();
    if (clean === '') return 0;
    return /^\d+$/.test(clean) ? Number(clean) : null;
};

/** 1000000 -> "1M", 500000 -> "500k" */
export const formatAmount = (amount) => {
    if (amount >= 1e6) return `${Number((amount / 1e6).toFixed(2))}M`;
    if (amount >= 1e3) return `${Number((amount / 1e3).toFixed(1))}k`;
    return String(amount);
};

export const isMine = (pieceId) => pieceId.startsWith(SEAT_PREFIX[MY_SEAT]);

export const pieceNumber = (pieceId) => pieceId.slice(1);

/** "Tu ficha 2" / "Ficha rival 3" (con mayúscula: siempre abre la frase). */
const pieceName = (pieceId) => capitalize(`${isMine(pieceId) ? 'tu ficha' : 'ficha rival'} ${pieceNumber(pieceId)}`);

export const place = (position) => {
    if (position === 'home') return 'casa';
    if (typeof position === 'number') return `casilla ${position}`;
    const step = Number(position.slice(1));
    return step === META_STEP ? 'META' : `pasillo ${step}`;
};

const stepsText = (steps, bonus) => (bonus ? `bono ${steps}` : `+${steps}`);

/** "+4" o "bono 20" de una opción del backend. */
export const stepsLabel = (option) => stepsText(option.pasos, option.esBono);

/** Un paso de una jugada analizada (step_json del backend): "Tu ficha 2: casilla 5 → casilla 9 (+4) · come". */
const describeStep = (step) => {
    const capture = step.captura ? ' · come' : '';
    return `${pieceName(step.ficha)}: ${place(step.origen)} → ${place(step.destino)} (${stepsLabel(step)})${capture}`;
};

/** Una jugada completa (lista de pasos del backend) en una línea. */
export const describePlay = (steps) => steps.map(describeStep).join(' · ');

/** "tus dados 5-3" / "dados del rival 4-3", de una entrada "tirada" del historial. */
export const rollLabel = (entry) => `${entry.esMio ? 'tus dados' : 'dados del rival'} ${entry.dados[0]}-${entry.dados[1]}`;

/** Una entrada del diario: dados, jugada, ajuste manual del tablero o abandono. */
export const describeEntry = (entry) => {
    switch (entry.tipo) {
        case 'tirada':
            return capitalize(rollLabel(entry));
        case 'ajuste':
            return `Ajuste del tablero · tira ${entry.turno === MY_SEAT ? 'tú' : 'el rival'}`;
        case 'abandono':
            return entry.ganador === MY_SEAT ? 'Abandono del rival · ganas tú' : 'Abandonaste · gana el rival';
        case 'jugada': {
            const who = entry.esMio ? 'Tú' : 'Rival';
            const capture = entry.captura ? ' · come' : '';
            return `${who}: ${place(entry.origen)} → ${place(entry.destino)} (${stepsText(entry.pasos, entry.bono)})${capture}`;
        }
        default:
            return entry.tipo;
    }
};

/** Lo que pasó además del propio movimiento: en una jugada, el primer evento es ese movimiento. */
export const extraEvents = (entry) => (entry.tipo === 'jugada' ? entry.eventos.slice(1) : entry.eventos);

/**
 * Evento crudo del motor ("MOVER:R1:4", "CAPTURA:Y2", "BONO_PERDIDO:20",
 * "TRIPLE_DOBLE"...) -> texto. Solo los que llevan ficha la nombran.
 */
export const describeEvent = (event) => {
    const [kind, detail, steps] = event.split(':');
    switch (kind) {
        case 'MOVER': return `${pieceName(detail)} avanza ${steps}`;
        case 'SACAR': return `${pieceName(detail)} sale de casa`;
        case 'CAPTURA': return `¡${pieceName(detail)} capturada! Vuelve a casa (bono de 20 para quien comió)`;
        case 'CAPTURA_SALIDA': return `¡${pieceName(detail)} capturada en la salida! Vuelve a casa (bono de 20 para quien sacó)`;
        case 'META': return `${pieceName(detail)} llega a la META (bono de 10)`;
        case 'BONO_PERDIDO': return `Bono de ${detail} perdido: ninguna ficha puede usarlo`;
        case 'TRIPLE_DOBLE': return '¡Tercer doble seguido! Se pierde el turno';
        case 'CASTIGO': return `${pieceName(detail)} vuelve a casa por el tercer doble`;
        default: return event;
    }
};