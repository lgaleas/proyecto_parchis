// frontend/src/utils/tiempo.js
/** Duraciones y horas para el entrenamiento (siempre en la hora del navegador). */

/** 42 -> "42 s", 900 -> "15 min", 4500 -> "1 h 15 min", 100000 -> "1 d 3 h". */
export const durationText = (seconds) => {
    if (seconds == null || !Number.isFinite(seconds)) return '—';
    const s = Math.max(0, Math.round(seconds));
    if (s < 60) return `${s} s`;
    const minutes = Math.round(s / 60);
    if (minutes < 60) return `${minutes} min`;
    const hours = Math.floor(minutes / 60);
    if (hours < 24) return `${hours} h ${String(minutes % 60).padStart(2, '0')} min`;
    return `${Math.floor(hours / 24)} d ${hours % 24} h`;
};

/** Hora a la que termina algo que dura `seconds` desde ahora: "18:42", o "mañana 02:10". */
export const finishText = (seconds) => {
    if (seconds == null || !Number.isFinite(seconds)) return '—';
    const end = new Date(Date.now() + seconds * 1000);
    const time = end.toLocaleTimeString('es-EC', { hour: '2-digit', minute: '2-digit' });
    const today = new Date();
    const days = Math.round((new Date(end.toDateString()) - new Date(today.toDateString())) / 86400000);
    if (days === 0) return time;
    if (days === 1) return `mañana ${time}`;
    return `${end.toLocaleDateString('es-EC', { weekday: 'long' })} ${time}`;
};