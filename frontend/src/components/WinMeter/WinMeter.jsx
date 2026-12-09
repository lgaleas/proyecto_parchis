// frontend/src/components/WinMeter/WinMeter.jsx
import Icon from '../Icon/Icon';
import { MIN_DELTA } from '../../utils/dice';
import { percent } from '../../utils/texts';

const verdict = (p) => {
    if (p >= 0.8) return 'Casi ganada';
    if (p >= 0.6) return 'Vas ganando';
    if (p > 0.4) return 'Partida pareja';
    if (p > 0.2) return 'Vas perdiendo';
    return 'Muy difícil';
};

const SPARK_W = 360;
const SPARK_H = 48;

const Sparkline = ({ values }) => {
    const points = values
        .map((v, i) => `${(i / Math.max(values.length - 1, 1)) * SPARK_W},${SPARK_H - v * SPARK_H}`)
        .join(' ');
    return (
        <svg className="spark" viewBox={`0 0 ${SPARK_W} ${SPARK_H}`} preserveAspectRatio="none" aria-hidden="true">
            <line x1="0" y1={SPARK_H / 2} x2={SPARK_W} y2={SPARK_H / 2} className="spark-mid" />
            {values.length > 1 && <polyline className="spark-line" points={points} />}
        </svg>
    );
};

/** Cambio del último registro en puntos de probabilidad (no en %). */
const Delta = ({ delta }) => {
    if (Math.abs(delta) < MIN_DELTA) return <span className="chip">0.0 pts</span>;
    const up = delta > 0;
    return (
        <span className={`chip ${up ? 'success' : 'danger'}`}>
            <Icon name={up ? 'arrow-up' : 'arrow-down'} size={12} />
            {(Math.abs(delta) * 100).toFixed(1)} pts
        </span>
    );
};

const WinMeter = ({ value, trend }) => {
    const known = value != null;
    const mine = known ? value * 100 : 50;
    const previous = trend.length >= 2 ? trend[trend.length - 2] : null;
    const delta = known && previous != null ? value - previous : 0;

    return (
        <section className="panel meter">
            <div className="meter-head">
                <span className="label">Probabilidad de ganar</span>
                <b className="meter-value">{known ? percent(value) : '—'}</b>
            </div>

            <svg
                className={`meter-bar-svg${known ? '' : ' empty'}`}
                viewBox="0 0 100 12"
                preserveAspectRatio="none"
                role="meter"
                aria-label="Tu probabilidad de ganar"
                aria-valuemin={0}
                aria-valuemax={100}
                aria-valuenow={known ? Math.round(mine) : undefined}
            >
                <rect x="0" y="0" width="100" height="12" className="meter-fill-rival" />
                <rect x="0" y="0" width={mine} height="12" className="meter-fill-mine" />
            </svg>

            {known && (
                <div className="chip-row">
                    <span className="chip brand">{verdict(value)}</span>
                    <Delta delta={delta} />
                </div>
            )}

            <Sparkline values={trend} />
        </section>
    );
};

export default WinMeter;