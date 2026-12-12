import React, { useEffect, useRef, useId, useState, type PointerEvent } from 'react';
import { money, type Total } from './api';
import { t as tr, useLocale } from './i18n';

const series = [
  { key: 'net', label: '净资产', color: 'var(--chart-net)' },
  { key: 'assets', label: '总资产', color: 'var(--chart-assets)' },
  { key: 'liabilities', label: '总负债', color: 'var(--chart-debt)' },
] as const;
type SeriesKey = (typeof series)[number]['key'];
const dateValue = (date: string) => Date.parse(date + 'T00:00:00Z');
export function nearestTrendIndex(rows: Pick<Total, 'date'>[], time: number) {
  let index = 0,
    distance = Infinity;
  rows.forEach((row, i) => {
    const next = Math.abs(dateValue(row.date) - time);
    if (next < distance) {
      index = i;
      distance = next;
    }
  });
  return index;
}
export function trendPath(
  rows: Total[],
  key: SeriesKey,
  x: (date: string) => number,
  y: (value: string) => number,
) {
  return rows
    .map((r, n) =>
      r.complete ? `${n === 0 || !rows[n - 1].complete ? 'M' : 'L'}${x(r.date)},${y(r[key])}` : '',
    )
    .join(' ');
}
export function trendDomain(rows: Total[], keys: SeriesKey[]) {
  const values = rows
    .filter((r) => r.complete)
    .flatMap((r) => keys.map((key) => Number(r[key])))
    .filter(Number.isFinite);
  if (!values.length) return { min: 0, max: 1 };
  const low = Math.min(...values),
    high = Math.max(...values);
  const padding = high === low ? Math.max(Math.abs(low) * 0.01, 1) : (high - low) * 0.08;
  return { min: low - padding, max: high + padding };
}
export function NetWorthChart({
  rows,
  base,
  from,
  to,
  focusNet = false,
}: {
  rows: Total[];
  base: string;
  from?: string;
  to?: string;
  focusNet?: boolean;
}) {
  const locale = useLocale();
  const [visible, setVisible] = useState<Record<SeriesKey, boolean>>({
    assets: !focusNet,
    liabilities: !focusNet,
    net: true,
  });
  const [activeDate, setActiveDate] = useState<string | null>(null);
  const tooltipId = useId();
  const plot = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(600);
  const hasPoints = rows.some((row) => row.complete);
  const someVisible = Object.values(visible).some(Boolean);
  useEffect(() => {
    const target = plot.current;
    if (!target) return;
    const resize = new ResizeObserver(([entry]) =>
      setWidth(Math.max(200, entry.contentRect.width)),
    );
    resize.observe(target);
    return () => resize.disconnect();
  }, [hasPoints, someVisible]);
  rows = rows.filter((r) => (!from || r.date >= from) && (!to || r.date <= to));
  const valid = rows.filter((r) => r.complete);
  if (!valid.length)
    return (
      <div className="empty">
        <h3>{tr('等待更多历史记录')}</h3>
        <p>{tr('所选范围内没有完整的余额和汇率记录。')}</p>
      </div>
    );
  const shown = series.filter((s) => visible[s.key]);
  const { min, max } = trendDomain(
    valid,
    shown.map((s) => s.key),
  );
  const fromDate = from || rows[0].date,
    toDate = to || rows.at(-1)!.date;
  const start = dateValue(fromDate),
    end = dateValue(toDate);
  const height = width < 430 ? 178 : 224;
  const tick = new Intl.NumberFormat(locale, { notation: 'compact', maximumSignificantDigits: 5 });
  const levels = [0, 1, 2, 3, 4].map((i) => min + ((max - min) * i) / 4);
  const ticks = levels.map((value) => tick.format(value));
  const showTicks = new Set(ticks).size === ticks.length;
  const left = showTicks
    ? 12 + Math.max(...ticks.map((text) => text.replace(/[^\x00-\x7f]/g, 'xx').length)) * 6.5
    : 6;
  const right = width - 9;
  const x = (date: string) =>
    start === end
      ? (left + right) / 2
      : left + ((dateValue(date) - start) / (end - start)) * (right - left);
  const y = (value: string | number) => 12 + ((max - Number(value)) / (max - min)) * (height - 24);
  const active = rows.find((r) => r.date === activeDate);
  function point(event: PointerEvent<SVGSVGElement>) {
    if (!shown.length) return;
    const matrix = event.currentTarget.getScreenCTM();
    if (!matrix) return;
    const position = new DOMPoint(event.clientX, event.clientY).matrixTransform(matrix.inverse());
    const time =
      start + Math.max(0, Math.min(1, (position.x - left) / (right - left))) * (end - start);
    setActiveDate(rows[nearestTrendIndex(rows, time)].date);
  }
  return (
    <div className="trend-chart">
      <div className="legend trend-legend" aria-label={tr('趋势折线显示设置')}>
        {series.map((s) => (
          <button
            key={s.key}
            type="button"
            aria-pressed={visible[s.key]}
            style={{ '--series': s.color } as React.CSSProperties}
            className={visible[s.key] ? 'trend-series' : 'trend-series is-hidden'}
            onClick={() => setVisible((v) => ({ ...v, [s.key]: !v[s.key] }))}
          >
            <span aria-hidden="true" />
            {tr(s.label)}
          </button>
        ))}
        <small>{base}</small>
      </div>
      {!shown.length ? (
        <p className="muted" role="status">
          {tr('已隐藏全部折线，点击上方名称可重新显示。')}
        </p>
      ) : (
        <>
          <p className="muted trend-help" id={tooltipId + '-help'}>
            {tr('点击名称切换折线；悬停或点击图表查看当天数据，方向键切换日期。')}
          </p>
          <div className="trend-plot" ref={plot}>
            <svg
              viewBox={[0, 0, width, height].join(' ')}
              className="chart"
              role="img"
              tabIndex={0}
              aria-label={tr('资产、负债和净资产历史趋势')}
              aria-describedby={tooltipId + '-help'}
              onPointerMove={point}
              onPointerDown={point}
              onPointerLeave={(e) => {
                if (e.pointerType === 'mouse' && document.activeElement !== e.currentTarget)
                  setActiveDate(null);
              }}
              onFocus={() => setActiveDate((current) => current || rows.at(-1)!.date)}
              onBlur={() => setActiveDate(null)}
              onKeyDown={(e) => {
                if (!['ArrowLeft', 'ArrowRight', 'Home', 'End', 'Escape'].includes(e.key)) return;
                e.preventDefault();
                if (e.key === 'Escape') {
                  setActiveDate(null);
                  return;
                }
                const current = rows.findIndex((r) => r.date === activeDate);
                const next =
                  e.key === 'Home'
                    ? 0
                    : e.key === 'End'
                      ? rows.length - 1
                      : Math.max(
                          0,
                          Math.min(
                            rows.length - 1,
                            (current < 0 ? rows.length - 1 : current) +
                              (e.key === 'ArrowLeft' ? -1 : 1),
                          ),
                        );
                setActiveDate(rows[next].date);
              }}
            >
              {levels.map((value, i) => (
                <g key={i} aria-hidden="true">
                  <line
                    x1={left}
                    y1={y(value)}
                    x2={right}
                    y2={y(value)}
                    stroke="var(--line)"
                    strokeDasharray="4 4"
                  />
                  {showTicks && (
                    <text
                      x={left - 9}
                      y={y(value) + 4}
                      textAnchor="end"
                      fontSize="11"
                      fill="var(--muted)"
                    >
                      {ticks[i]}
                    </text>
                  )}
                </g>
              ))}
              {min <= 0 && max >= 0 && (
                <line x1={left} y1={y('0')} x2={right} y2={y('0')} stroke="var(--muted)" />
              )}
              {visible.net && rows.length > 1 && rows.every((row) => row.complete) && (
                <>
                  <defs>
                    <linearGradient id={tooltipId + '-fill'} x1="0" y1="0" x2="0" y2="1">
                      <stop stopColor="var(--chart-net)" stopOpacity=".18" />
                      <stop offset="1" stopColor="var(--chart-net)" stopOpacity=".01" />
                    </linearGradient>
                  </defs>
                  <path
                    fill={'url(#' + tooltipId + '-fill)'}
                    d={
                      trendPath(rows, 'net', x, y) +
                      ' L' +
                      x(rows.at(-1)!.date) +
                      ',' +
                      (height - 12) +
                      ' L' +
                      x(rows[0].date) +
                      ',' +
                      (height - 12) +
                      ' Z'
                    }
                  />
                </>
              )}
              {shown.map((s) => (
                <path
                  key={s.key}
                  data-series={s.key}
                  d={trendPath(rows, s.key, x, y)}
                  fill="none"
                  stroke={s.color}
                  strokeWidth={s.key === 'net' ? 2.6 : 1.9}
                  strokeLinejoin="round"
                  strokeLinecap="round"
                />
              ))}
              {active && (
                <line
                  x1={x(active.date)}
                  x2={x(active.date)}
                  y1="12"
                  y2={height - 12}
                  stroke="#93a0b7"
                  strokeDasharray="4 4"
                />
              )}
              {shown.map((s) =>
                rows
                  .filter(
                    (r, i) =>
                      r.complete &&
                      (valid.length <= 12 ||
                        r.date === activeDate ||
                        i === rows.length - 1 ||
                        (i > 0 && !rows[i - 1].complete) ||
                        !rows[i + 1]?.complete),
                  )
                  .map((r) => (
                    <circle
                      key={s.key + r.date}
                      cx={x(r.date)}
                      cy={y(r[s.key])}
                      r={activeDate === r.date ? 5 : 3.5}
                      stroke="var(--surface)"
                      strokeWidth="1.5"
                      fill={s.color}
                    >
                      <title>{r.date + ' · ' + tr(s.label) + ' ' + money(r[s.key], base)}</title>
                    </circle>
                  )),
              )}
            </svg>
            {active && (
              <section
                className="trend-tooltip"
                id={tooltipId}
                role="status"
                aria-label={tr('当天趋势数据')}
              >
                <strong>{active.date}</strong>
                {active.complete ? (
                  <dl>
                    {shown.map((s) => (
                      <React.Fragment key={s.key}>
                        <dt>
                          <span style={{ color: s.color }} aria-hidden="true">
                            ●
                          </span>{' '}
                          {tr(s.label)}
                        </dt>
                        <dd>{money(active[s.key], base)}</dd>
                      </React.Fragment>
                    ))}
                  </dl>
                ) : (
                  <p>{tr('当天估值或汇率不完整，无法显示完整总额。')}</p>
                )}
              </section>
            )}
          </div>
        </>
      )}
      <div className="chart-dates">
        <span>{fromDate}</span>
        <span>{toDate}</span>
      </div>
      {rows.some((r) => !r.complete) && (
        <p className="muted">{tr('缺失汇率的日期未绘制，曲线在该处断开。')}</p>
      )}
    </div>
  );
}
