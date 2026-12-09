// frontend/src/components/Entrenamiento/RunInfo.jsx
import Icon from '../Icon/Icon';
import { fixed } from '../../utils/informes';

/** Núcleos, memoria y GPU de la máquina. */
export const SystemChips = ({ system }) => {
    if (!system) return null;
    return (
        <div className="run-args">
            <span className="chip">
                <Icon name="cpu" size={12} />
                {system.nucleosFisicos} núcleos físicos · {system.nucleosLogicos} lógicos
            </span>
            {system.memoriaTotalGB != null && (
                <span className="chip">RAM {fixed(system.memoriaLibreGB, 1)} libres de {fixed(system.memoriaTotalGB, 1)} GB</span>
            )}
            <span className={`chip ${system.gpu ? 'success' : ''}`}>{system.gpu ? 'GPU disponible' : 'Sin GPU'}</span>
        </div>
    );
};

/** Parámetros de la corrida, plegados: en móvil son demasiados chips para tenerlos siempre a la vista. */
export const RunArgs = ({ args }) => (
    <details className="advanced">
        <summary>Parámetros de la corrida</summary>
        <div className="run-args">
            <span className="chip">desde {args.desde ?? 'red nueva'}</span>
            <span className="chip">destino {args.modelo}</span>
            <span className="chip brand">evaluación a profundidad {args.profundidad}</span>
            <span className="chip">{args.partidas_eval} partidas por evaluación</span>
            <span className="chip">pérdida {args.perdida}</span>
            <span className="chip">lr {args.lr} a {args.lr_final}</span>
            <span className="chip">λ {args.lambda_}</span>
            <span className="chip">{args.procesos} procesos</span>
            {args.dispositivo && <span className="chip">{args.dispositivo}</span>}
            {args.trabajo && <span className="chip info">copia en {args.trabajo}</span>}
        </div>
    </details>
);