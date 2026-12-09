// frontend/src/components/RivalPanel/RivalPanel.jsx
import { pieceNumber } from '../../utils/texts';

const RivalPanel = ({ decision, selectedPiece }) => (
    <section className="panel">
        <h3>{decision.tipo === 'bonus' ? `Bono de ${decision.bono} del rival` : '¿Qué movió el rival?'}</h3>
        <p className="prompt">
            {selectedPiece
                ? <>Ficha rival <b className="tabular">{pieceNumber(selectedPiece)}</b>: toca su casilla destino.</>
                : <>Toca la ficha que movió{decision.obligado && ' (obligado a romper bloqueo)'} y luego su destino.</>}
        </p>
    </section>
);

export default RivalPanel;