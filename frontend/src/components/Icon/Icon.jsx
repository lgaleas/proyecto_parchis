// frontend/src/components/Icon/Icon.jsx
import './Icon.css';

/**
 * Iconos de la interfaz: SVG de trazo (viewBox 24, grosor 2) que heredan
 * el color del texto. Tamaños recomendados: 12, 16, 20, 24 (múltiplos de 4).
 * Nunca se usan emojis ni símbolos tipográficos como icono.
 */
const SHAPES = {
    dice: (
        <>
            <rect x="3" y="3" width="18" height="18" rx="4" />
            <circle cx="8.5" cy="8.5" r="1" fill="currentColor" stroke="none" />
            <circle cx="15.5" cy="8.5" r="1" fill="currentColor" stroke="none" />
            <circle cx="12" cy="12" r="1" fill="currentColor" stroke="none" />
            <circle cx="8.5" cy="15.5" r="1" fill="currentColor" stroke="none" />
            <circle cx="15.5" cy="15.5" r="1" fill="currentColor" stroke="none" />
        </>
    ),
    chart: <path d="M5 20V11M12 20V4M19 20v-6" />,
    cpu: (
        <>
            <rect x="6" y="6" width="12" height="12" rx="2" />
            <rect x="9.5" y="9.5" width="5" height="5" rx="1" />
            <path d="M9 2v4M15 2v4M9 18v4M15 18v4M2 9h4M2 15h4M18 9h4M18 15h4" />
        </>
    ),
    clock: (
        <>
            <circle cx="12" cy="12" r="9" />
            <path d="M12 7v5l3 2" />
        </>
    ),
    alert: (
        <>
            <path d="M12 3 22 20H2z" />
            <path d="M12 10v4" />
            <path d="M12 17.01v.01" />
        </>
    ),
    check: <path d="M5 12.5l4.5 4.5L19 7" />,
    'check-circle': (
        <>
            <circle cx="12" cy="12" r="9" />
            <path d="M8 12.5l3 3 5-6" />
        </>
    ),
    x: <path d="M6 6l12 12M18 6 6 18" />,
    plus: <path d="M12 5v14M5 12h14" />,
    minus: <path d="M5 12h14" />,
    gem: (
        <>
            <path d="M6 3h12l4 6-10 12L2 9z" />
            <path d="M2 9h20M9 3l-1 6 4 12M15 3l1 6-4 12" />
        </>
    ),
    target: (
        <>
            <circle cx="12" cy="12" r="9" />
            <circle cx="12" cy="12" r="5" />
            <circle cx="12" cy="12" r="1" fill="currentColor" />
        </>
    ),
    rotate: (
        <>
            <path d="M21 12a9 9 0 1 1-3-6.7" />
            <path d="M21 4v5h-5" />
        </>
    ),
    sliders: (
        <>
            <path d="M4 7h9M17 7h3M4 17h3M11 17h9" />
            <circle cx="15" cy="7" r="2" />
            <circle cx="9" cy="17" r="2" />
        </>
    ),
    coins: (
        <>
            <circle cx="12" cy="12" r="9" />
            <path d="M12 7v10M9.5 9.5H14a1.5 1.5 0 0 1 0 3h-4a1.5 1.5 0 0 0 0 3h4.5" />
        </>
    ),
    piece: (
        <>
            <circle cx="12" cy="7" r="3" />
            <path d="M8 21h8M9 21c0-4 1-6 3-8 2 2 3 4 3 8" />
        </>
    ),
    play: <polygon points="7 4 20 12 7 20" fill="currentColor" />,
    pause: (
        <>
            <rect x="6" y="5" width="4" height="14" rx="1" fill="currentColor" />
            <rect x="14" y="5" width="4" height="14" rx="1" fill="currentColor" />
        </>
    ),
    'skip-back': (
        <>
            <path d="M6 5v14" />
            <polygon points="20 5 9 12 20 19" fill="currentColor" />
        </>
    ),
    'skip-forward': (
        <>
            <path d="M18 5v14" />
            <polygon points="4 5 15 12 4 19" fill="currentColor" />
        </>
    ),
    'chevron-left': <path d="M15 6l-6 6 6 6" />,
    'chevron-right': <path d="M9 6l6 6-6 6" />,
    star: <polygon points="12 3 14.8 9 21 9.7 16.3 14 17.8 20.5 12 17 6.2 20.5 7.7 14 3 9.7 9.2 9" fill="currentColor" />,
    swords: (
        <>
            <path d="M14.5 17.5 3 6V3h3l11.5 11.5" />
            <path d="M13 19l6-6M16 16l4 4M19 21l2-2" />
            <path d="M14.5 6.5 18 3h3v3l-3.5 3.5" />
            <path d="M5 14l4 4M7 17l-3 3M3 19l2 2" />
        </>
    ),
    trophy: (
        <>
            <path d="M8 4h8v6a4 4 0 0 1-8 0z" />
            <path d="M8 6H4v2a4 4 0 0 0 4 4M16 6h4v2a4 4 0 0 1-4 4" />
            <path d="M12 14v4M8 20h8" />
        </>
    ),
    'arrow-up': <path d="M12 19V5M6 11l6-6 6 6" />,
    'arrow-down': <path d="M12 5v14M6 13l6 6 6-6" />,
    'arrow-right': <path d="M5 12h14M13 6l6 6-6 6" />,
    undo: <path d="M9 14 4 9l5-5M4 9h10a6 6 0 0 1 0 12h-3" />,
    redo: <path d="m15 14 5-5-5-5M20 9H10a6 6 0 0 0 0 12h3" />,
    clipboard: (
        <>
            <rect x="5" y="4" width="14" height="17" rx="2" />
            <rect x="9" y="2" width="6" height="4" rx="1" />
        </>
    ),
    trash: <path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v6M14 11v6" />,
    stop: <rect x="6" y="6" width="12" height="12" rx="2" fill="currentColor" />,
    pencil: <path d="M4 20l1-4L16 5l3 3L8 19zM14 7l3 3" />,
    'trend-up': <path d="M3 17l6-6 4 4 8-8M15 7h6v6" />,
    'trend-down': <path d="M3 7l6 6 4-4 8 8M15 17h6v-6" />,
    info: (
        <>
            <circle cx="12" cy="12" r="9" />
            <path d="M12 11v6M12 7.01v.01" />
        </>
    ),
    loader: <path d="M21 12a9 9 0 1 1-6.2-8.6" />,
    brain: (
        <>
            <path d="M12 5a3 3 0 0 0-5.7-1.3A3 3 0 0 0 4 9a3 3 0 0 0 .5 4.5A3.5 3.5 0 0 0 8 18.5a3 3 0 0 0 4 1.5z" />
            <path d="M12 5a3 3 0 0 1 5.7-1.3A3 3 0 0 1 20 9a3 3 0 0 1-.5 4.5 3.5 3.5 0 0 1-3.5 5 3 3 0 0 1-4 1.5" />
        </>
    ),
    flag: <path d="M5 21V4M5 4h11l-2 4 2 4H5" />,
    save: (
        <>
            <path d="M5 4h11l3 3v13H5z" />
            <path d="M8 4v5h7V4M8 20v-6h8v6" />
        </>
    ),
    scale: (
        <>
            <path d="M12 4v16M7 20h10M5 7h14" />
            <path d="M5 7l-3 7a3 3 0 0 0 6 0zM19 7l-3 7a3 3 0 0 0 6 0z" />
        </>
    ),
    database: (
        <>
            <ellipse cx="12" cy="6" rx="7" ry="3" />
            <path d="M5 6v12c0 1.7 3.1 3 7 3s7-1.3 7-3V6M5 12c0 1.7 3.1 3 7 3s7-1.3 7-3" />
        </>
    ),
};

const Icon = ({ name, size = 16, spin = false, title }) => (
    <svg
        className={`icon${spin ? ' spin' : ''}`}
        width={size}
        height={size}
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
        role={title ? 'img' : undefined}
        aria-label={title}
        aria-hidden={title ? undefined : true}
    >
        {title && <title>{title}</title>}
        {SHAPES[name]}
    </svg>
);

export default Icon;