// frontend/src/components/Informes/charts.jsx
import { useLayoutEffect, useRef, useState } from 'react';
import Icon from '../Icon/Icon';

const M = { top: 12, right: 16, bottom: 40, left: 56 };
const X_TICK_SPACE = 72;
const Y_TICKS = 5;

const niceStep = (raw) => {
    if (!(raw > 0)) return 1;
    const power = 10 ** Math.floor(Math.log10(raw));
    const f = raw / power;
    let nice = 10;
    if (f <= 1) nice = 1;
    else if (f <= 2) nice = 2;
    else if (f <= 5) nice = 5;
    return nice * power;
};

const ticksOf = ([lo, hi], count) => {
    const step = niceStep((hi - lo) / Math.max(1, count));
    const ticks = [];
    for (let v = Math.ceil(lo / step) * step; v <= hi + step / 1e6; v += step) ticks.push(Number(v.toPrecision(12)));
    return ticks;
};

const scale = ([d0, d1], [r0, r1]) => (v) => (d1 === d0 ? (r0 + r1) / 2 : r0 + ((v - d0) / (d1 - d0)) * (r1 - r0));

const extent = (values, include = []) => {
    const finite = [...values, ...include].filter(Number.isFinite);
    if (!finite.length) return [0, 1];
    const lo = Math.min(...finite);
    const hi = Math.max(...finite);
    if (lo !== hi) return [lo, hi];
    const pad = Math.abs(lo) * 0.1 || 0.01;
    return [lo - pad, hi + pad];
};

const xTickCount = (width) => Math.floor((width - M.left - M.right) / X_TICK_SPACE);

const useWidth = () => {
    const ref = useRef(null);
    const [width, setWidth] = useState(0);
    useLayoutEffect(() => {
        const observer = new ResizeObserver(([entry]) => setWidth(Math.floor(entry.contentRect.width)));
        observer.observe(ref.current);
        return () => observer.disconnect();
    }, []);
    return [ref, width];
};

const Frame = ({ height, label, render }) => {
    const [ref, width] = useWidth();
    return (
        <div className="chart" ref={ref} style={{ height }}>
            {width > 0 && (
                <svg width={width} height={height} role="img" aria-label={label}>{render(width)}</svg>
            )}
        </div>
    );
};

const Axes = ({ width, height, x, y, xTicks, yTicks, formatX, formatY, xTitle, yTitle }) => (
    <g className="axes">
        {yTicks.map((t) => (
            <g key={`y${t}`}>
                <line className="gridline" x1={M.left} x2={width - M.right} y1={y(t)} y2={y(t)} />
                <text x={M.left - 8} y={y(t)} textAnchor="end" dominantBaseline="middle">{formatY(t)}</text>
            </g>
        ))}
        {xTicks.map((t) => (
            <text key={`x${t}`} x={x(t)} y={height - M.bottom + 16} textAnchor="middle">{formatX(t)}</text>
        ))}
        {xTitle && (
            <text className="axis-title" x={(M.left + width - M.right) / 2} y={height - 8} textAnchor="middle">{xTitle}</text>
        )}
        {yTitle && (
            <text className="axis-title" textAnchor="middle" transform={`translate(12 ${(M.top + height - M.bottom) / 2}) rotate(-90)`}>
                {yTitle}
            </text>
        )}
    </g>
);

const RefLines = ({ refs, width, y }) => refs.map((r) => (
    <g key={`${r.y}-${r.label ?? ''}`} className={`ref tone-${r.tone ?? 'muted'}`}>
        <line x1={M.left} x2={width - M.right} y1={y(r.y)} y2={y(r.y)} />
        {r.label && <text x={width - M.right - 4} y={y(r.y) - 4} textAnchor="end">{r.label}</text>}
    </g>
));

export const LineChart = ({
    series = [], bands = [], refs = [], xDomain, yDomain, xInteger = false,
    formatX = String, formatY = String, xTitle, yTitle, height = 240, label,
}) => (
    <Frame height={height} label={label} render={(width) => {
        const xDom = xDomain ?? extent([
            ...series.flatMap((s) => s.points.map((p) => p[0])),
            ...bands.flatMap((b) => b.points.map((p) => p[0])),
        ]);
        const yDom = yDomain ?? extent(
            [...series.flatMap((s) => s.points.map((p) => p[1])), ...bands.flatMap((b) => b.points.flatMap((p) => [p[1], p[2]]))],
            refs.map((r) => r.y),
        );
        const x = scale(xDom, [M.left, width - M.right]);
        const y = scale(yDom, [height - M.bottom, M.top]);
        const xTicks = ticksOf(xDom, xTickCount(width)).filter((t) => !xInteger || Number.isInteger(t));
        return (
            <>
                <Axes width={width} height={height} x={x} y={y} xTicks={xTicks} yTicks={ticksOf(yDom, Y_TICKS)}
                    formatX={formatX} formatY={formatY} xTitle={xTitle} yTitle={yTitle} />
                {bands.map((b) => (
                    <polygon
                        key={b.id}
                        className={`band tone-${b.tone}`}
                        points={[
                            ...b.points.map((p) => `${x(p[0])},${y(p[2])}`),
                            ...[...b.points].reverse().map((p) => `${x(p[0])},${y(p[1])}`),
                        ].join(' ')}
                    />
                ))}
                <RefLines refs={refs} width={width} y={y} />
                {series.map((s) => (
                    <g key={s.id} className={`tone-${s.tone}`}>
                        <polyline
                            className="line"
                            points={s.points.map((p) => `${x(p[0])},${y(p[1])}`).join(' ')}
                            strokeWidth={s.width ?? 2}
                            strokeOpacity={s.opacity ?? 1}
                            strokeDasharray={s.dashed ? '8 4' : undefined}
                        >
                            {s.title && <title>{s.title}</title>}
                        </polyline>
                        {s.dots && s.points.map((p) => (
                            <circle key={p[0]} className="dot" cx={x(p[0])} cy={y(p[1])} r={4}>
                                <title>{`${formatX(p[0])}: ${formatY(p[1])}`}</title>
                            </circle>
                        ))}
                    </g>
                ))}
            </>
        );
    }} />
);

export const BarChart = ({
    categories, series, refs = [], yDomain, formatY = String, xTitle, yTitle, height = 240, label, tickEvery,
}) => (
    <Frame height={height} label={label} render={(width) => {
        const values = series.flatMap((s) => s.values.flatMap((v, i) => (
            v == null ? [] : [v - (s.errors?.[i] ?? 0), v + (s.errors?.[i] ?? 0)]
        )));
        const yDom = yDomain ?? extent(values, [0, ...refs.map((r) => r.y)]);
        const y = scale(yDom, [height - M.bottom, M.top]);
        const inner = width - M.left - M.right;
        const slot = inner / Math.max(1, categories.length);
        const barWidth = Math.max(1, (slot * 0.8) / series.length);
        const center = (i) => M.left + slot * (i + 0.5);
        const every = tickEvery ?? Math.max(1, Math.ceil(categories.length / Math.max(1, Math.floor(inner / 56))));
        const xTicks = categories.map((_, i) => i).filter((i) => i % every === 0);
        return (
            <>
                <Axes width={width} height={height} x={center} y={y} xTicks={xTicks} yTicks={ticksOf(yDom, Y_TICKS)}
                    formatX={(i) => categories[i]} formatY={formatY} xTitle={xTitle} yTitle={yTitle} />
                <line className="zero" x1={M.left} x2={width - M.right} y1={y(0)} y2={y(0)} />
                {series.map((s, k) => s.values.map((v, i) => {
                    if (v == null) return null;
                    const left = center(i) - (barWidth * series.length) / 2 + k * barWidth;
                    const error = s.errors?.[i] ?? 0;
                    return (
                        <g key={`${s.id}-${categories[i]}`} className={`tone-${s.tones?.[i] ?? s.tone}`}>
                            <rect
                                className="bar"
                                x={left + (barWidth > 4 ? 1 : 0)}
                                y={Math.min(y(v), y(0))}
                                width={Math.max(1, barWidth > 4 ? barWidth - 2 : barWidth)}
                                height={Math.max(1, Math.abs(y(v) - y(0)))}
                                rx={barWidth >= 8 ? 4 : 0}
                            >
                                <title>{s.titles?.[i] ?? `${s.name ? `${s.name} · ` : ''}${categories[i]}: ${formatY(v)}`}</title>
                            </rect>
                            {error > 0 && (
                                <line className="error" x1={left + barWidth / 2} x2={left + barWidth / 2} y1={y(v - error)} y2={y(v + error)} />
                            )}
                        </g>
                    );
                }))}
                <RefLines refs={refs} width={width} y={y} />
            </>
        );
    }} />
);

export const ScatterChart = ({
    points, xDomain, yDomain, formatX = String, formatY = String, xTitle, yTitle, height = 280, label, onPick,
}) => (
    <Frame height={height} label={label} render={(width) => {
        const xDom = xDomain ?? extent(points.map((p) => p.x));
        const yDom = yDomain ?? extent(points.map((p) => p.y));
        const x = scale(xDom, [M.left, width - M.right]);
        const y = scale(yDom, [height - M.bottom, M.top]);
        return (
            <>
                <Axes width={width} height={height} x={x} y={y} xTicks={ticksOf(xDom, xTickCount(width))}
                    yTicks={ticksOf(yDom, Y_TICKS)} formatX={formatX} formatY={formatY} xTitle={xTitle} yTitle={yTitle} />
                {xDom[0] < 0 && xDom[1] > 0 && <line className="zero" x1={x(0)} x2={x(0)} y1={M.top} y2={height - M.bottom} />}
                {yDom[0] < 0 && yDom[1] > 0 && <line className="zero" x1={M.left} x2={width - M.right} y1={y(0)} y2={y(0)} />}
                {points.map((p) => (
                    <circle
                        key={p.id}
                        className={`dot tone-${p.tone}${onPick ? ' pickable' : ''}`}
                        cx={x(p.x)}
                        cy={y(p.y)}
                        r={8}
                        onClick={onPick ? () => onPick(p.id) : undefined}
                    >
                        <title>{p.title}</title>
                    </circle>
                ))}
            </>
        );
    }} />
);

export const Legend = ({ items }) => (
    <div className="legend">
        {items.map((item) => (
            <span key={item.label} className={`legend-item tone-${item.tone}`}>
                <i aria-hidden="true" />
                <span>{item.label}</span>
            </span>
        ))}
    </div>
);

/** Explicación de una tarjeta: oculta tras un icono para que quien la necesita la abra y el resto no la vea. */
const InfoTip = ({ children }) => (
    <details className="info-tip">
        <summary aria-label="Qué significa esto"><Icon name="info" /></summary>
        <p>{children}</p>
    </details>
);

export const Card = ({ title, hint, wide = false, children }) => (
    <section className={`panel report-card${wide ? ' wide' : ''}`}>
        <div className="card-head">
            <h3>{title}</h3>
            {hint && <InfoTip>{hint}</InfoTip>}
        </div>
        {children}
    </section>
);

export const Kpi = ({ label, value, sub, tone, icon }) => (
    <div className={`kpi${tone ? ` ${tone}` : ''}`}>
        <span className="kpi-head label">
            {icon && <Icon name={icon} />}
            {label}
        </span>
        <b className="kpi-value">{value}</b>
        {sub && <span className="hint">{sub}</span>}
    </div>
);

/**
 * Medidor de una fracción 0..1: barra con color semántico y la cifra al lado.
 * `tone` = 'good' | 'warn' | 'bad' | 'brand' | '' (gris).
 */
export const Gauge = ({ value, tone = '', children }) => {
    if (value == null) return <span className="muted">—</span>;
    return (
        <span className={`gauge ${tone}`}>
            <progress className="gauge-bar" max={1} value={Math.min(1, Math.max(0, value))} aria-hidden="true" />
            <span className="gauge-value">{children}</span>
        </span>
    );
};

export const Empty = ({ children = 'Aún no hay datos suficientes.' }) => <p className="hint">{children}</p>;