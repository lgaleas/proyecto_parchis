// frontend/src/components/Entrenamiento/ModelsTable.jsx
import Icon from '../Icon/Icon';
import { Card } from '../Informes/charts';
import { KINDS } from './constants';

/**
 * Modelos de models/ y de las corridas (copias de trabajo). «Aplicar» y «Borrar» las confirma Entrenamiento.
 * Dos modelos con la misma huella tienen los mismos pesos: aplicar uno idéntico al que está en uso no hace nada.
 */
const ModelsTable = ({ models, locked, busy, onApply, onDelete }) => {
    const inUse = models.find((m) => m.enUso);
    const twinsOf = (model) => (model.huella
        ? models.filter((m) => m.huella === model.huella && m.ruta !== model.ruta)
        : []);

    return (
        <Card
            wide
            title="Modelos"
            hint="«Aplicar» guarda antes el modelo en uso en models/respaldos/ y lo sustituye: la web lo usa al momento. Los respaldos que se conservan se cambian en Sistema."
        >
            <div className="table-scroll">
                <table className="data-table">
                    <thead>
                        <tr>
                            <th scope="col">Archivo</th>
                            <th scope="col">Tipo</th>
                            <th scope="col" className="num">Capa oculta</th>
                            <th scope="col">Modificado</th>
                            <th scope="col" className="num">Acción</th>
                        </tr>
                    </thead>
                    <tbody>
                        {models.map((model) => {
                            const [chip, text] = KINDS[model.tipo] ?? KINDS.otro;
                            const twins = twinsOf(model);
                            const sameAsInUse = !model.enUso && inUse?.huella != null && model.huella === inUse.huella;
                            return (
                                <tr key={model.ruta} className={model.enUso ? 'chosen' : undefined}>
                                    <td title={model.huella ? `Huella ${model.huella.slice(0, 8)}` : undefined}>{model.ruta}</td>
                                    <td>
                                        <span className={`chip ${chip}`}>{text}</span>
                                        {!model.compatible && (
                                            <> <span className="chip danger" title={model.motivo}>incompatible</span></>
                                        )}
                                        {twins.length > 0 && (
                                            <> <span className="chip info" title={`Mismos pesos que:\n${twins.map((t) => t.ruta).join('\n')}`}>
                                                {sameAsInUse ? 'igual al modelo en uso' : 'copia idéntica'}
                                            </span></>
                                        )}
                                    </td>
                                    <td className="num">{model.oculta ?? '—'}</td>
                                    <td>{model.modificado.replace('T', ' ')}</td>
                                    <td className="num">
                                        <button
                                            className="ghost"
                                            disabled={busy || locked || model.enUso || !model.compatible || sameAsInUse}
                                            title={sameAsInUse ? 'Ya tiene los mismos pesos que el modelo en uso' : 'Usar este modelo en la web'}
                                            onClick={() => onApply(model.ruta)}
                                        >
                                            <Icon name="check" />
                                            Aplicar
                                        </button>
                                        {' '}
                                        <button
                                            className="ghost"
                                            disabled={busy || locked || model.enUso}
                                            title={model.enUso ? 'Es el modelo que usa la web: aplica otro antes de borrarlo' : 'Borrar del disco'}
                                            aria-label={`Borrar ${model.ruta}`}
                                            onClick={() => onDelete(model.ruta)}
                                        >
                                            <Icon name="trash" />
                                        </button>
                                    </td>
                                </tr>
                            );
                        })}
                    </tbody>
                </table>
            </div>
        </Card>
    );
};

export default ModelsTable;