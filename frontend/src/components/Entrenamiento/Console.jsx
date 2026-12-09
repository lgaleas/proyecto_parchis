// frontend/src/components/Entrenamiento/Console.jsx
import { useEffect, useRef } from 'react';

/** Consola del entrenamiento: siempre muestra lo último. */
const Console = ({ lines }) => {
    const ref = useRef(null);
    useEffect(() => {
        if (ref.current) ref.current.scrollTop = ref.current.scrollHeight;
    }, [lines]);
    return <pre ref={ref} className="console">{lines.join('\n')}</pre>;
};

export default Console;