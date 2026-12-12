import { useEffect, useRef, useState } from 'react';
import { ChevronLeft, ChevronRight } from 'lucide-react';
import { readView, money, today } from './api';
import { t, useLocale } from './i18n';
import {
  activeDay,
  monthTotals,
  shiftMonth,
  type CalendarDetail,
  type CalendarMonth,
} from './calendar-data';
import './calendar.css';

type Props = {
  revealed: boolean;
  baseCurrency: string;
  refreshVersion: number;
  syncProfile: () => void;
  report: (error: unknown) => void;
};

function useCalendarRead<T extends CalendarMonth | CalendarDetail>(path: string, scope: Props) {
  const { revealed, baseCurrency, refreshVersion, report } = scope;
  const [attempt, retry] = useState(0);
  const [result, setResult] = useState<{
    key: string;
    value?: T;
    error?: string;
    stale?: boolean;
  }>();
  const key = [path, revealed, baseCurrency, refreshVersion, attempt].join('|');
  const onError = useRef(report);
  onError.current = report;
  useEffect(() => {
    if (!path || !refreshVersion) return;
    return readView<T>(
      path,
      (value) => {
        if (value.revealed !== revealed || value.baseCurrency !== baseCurrency)
          setResult({ key, error: '显示范围已变化，请重新加载', stale: true });
        else setResult({ key, value });
      },
      (error) => {
        if (error.status === 401) onError.current(error);
        else setResult({ key, error: error.message });
      },
    );
  }, [key, path, revealed, baseCurrency, refreshVersion]);
  const current = result?.key === key ? result : undefined;
  return {
    value: current?.value,
    error: current?.error,
    loading: !current,
    retry: current?.stale ? scope.syncProfile : () => retry((version) => version + 1),
  };
}

function Retry({ message, retry }: { message: string; retry: () => void }) {
  return (
    <div className="reload-note" role="alert">
      {t(message)}
      <button className="secondary" onClick={retry}>
        {t('重试')}
      </button>
    </div>
  );
}

export function Calendar(props: Props) {
  const locale = useLocale();
  const currentDay = today();
  const currentMonth = currentDay.slice(0, 7);
  const [month, setMonth] = useState(currentMonth);
  const [choice, setChoice] = useState('');
  const snapshot = useCalendarRead<CalendarMonth>('/calendar?month=' + month, props);
  const days = snapshot.value?.items ?? [];
  const selected = choice || activeDay(days, currentDay);
  const day = days.find((d) => d.date === selected);
  const detail = useCalendarRead<CalendarDetail>(
    day ? '/calendar/day?date=' + selected : '',
    props,
  );
  const base = props.baseCurrency;
  const totals = monthTotals(days);
  const compact = new Intl.NumberFormat(locale, {
    notation: 'compact',
    maximumSignificantDigits: 3,
    useGrouping: false,
  });
  const price = (value: string) =>
    Number(value) < 100 ? String(Number(value)) : compact.format(Number(value));
  const offset = (new Date(month + '-01T00:00:00Z').getUTCDay() + 6) % 7;
  function changeMonth(value: string) {
    if (!/^[0-9]{4}-(0[1-9]|1[012])$/.test(value) || value < '1900-01' || value > currentMonth)
      return;
    setMonth(value);
    setChoice('');
  }
  return (
    <div className="calendar-layout">
      <section className="panel calendar-panel">
        <div className="month-controls">
          <button
            className="icon"
            aria-label={t('上个月')}
            disabled={month === '1900-01'}
            onClick={() => changeMonth(shiftMonth(month, -1))}
          >
            <ChevronLeft size={19} />
          </button>
          <input
            aria-label={t('月份')}
            type="month"
            min="1900-01"
            max={currentMonth}
            value={month}
            onChange={(e) => changeMonth(e.target.value)}
          />
          <button
            className="icon"
            aria-label={t('下个月')}
            disabled={month >= currentMonth}
            onClick={() => changeMonth(shiftMonth(month, 1))}
          >
            <ChevronRight size={19} />
          </button>
          <button
            className="text"
            onClick={() => {
              setMonth(currentMonth);
              setChoice(currentDay);
            }}
          >
            {t('今天')}
          </button>
        </div>
        {snapshot.error ? (
          <Retry message={snapshot.error} retry={snapshot.retry} />
        ) : snapshot.loading ? (
          <p role="status">{t('正在刷新数据…')}</p>
        ) : (
          <>
            <div className="calendar-totals">
              {totals ? (
                <>
                  <span className="income-text">
                    {t('本月收入')} {money(totals.income, base)}
                  </span>
                  <span className="danger-text">
                    {t('本月支出')} {money(totals.expense, base)}
                  </span>
                </>
              ) : (
                <span className="muted">!　{t('缺少汇率，暂不汇总')}</span>
              )}
            </div>
            <div className="calendar-grid">
              {['一', '二', '三', '四', '五', '六', '日'].map((v) => (
                <span className="weekday" key={v}>
                  {t(v)}
                </span>
              ))}
              {Array.from({ length: offset }, (_, i) => (
                <span key={i} />
              ))}
              {days.map((d) => (
                <button
                  key={d.date}
                  disabled={d.date > currentDay}
                  aria-label={
                    d.date +
                    ' · ' +
                    (d.complete
                      ? t('收入') +
                        ' ' +
                        money(d.income, base) +
                        ' · ' +
                        t('支出') +
                        ' ' +
                        money(d.expense, base)
                      : t('缺少汇率'))
                  }
                  aria-pressed={d.date === selected}
                  aria-current={d.date === currentDay ? 'date' : undefined}
                  className="calendar-day"
                  onClick={() => setChoice(d.date)}
                >
                  <strong>{Number(d.date.slice(-2))}</strong>
                  {!d.complete ? (
                    <small className="missing-fx" aria-hidden="true">
                      !
                    </small>
                  ) : (
                    <>
                      {Number(d.income) > 0 && (
                        <small className="income-text">+{price(d.income)}</small>
                      )}
                      {Number(d.expense) > 0 && (
                        <small className="danger-text">−{price(d.expense)}</small>
                      )}
                    </>
                  )}
                </button>
              ))}
            </div>
            <details className="calendar-explanation">
              <summary>{t('计算说明')}</summary>
              <p>
                {t(
                  '按账户余额变动估算；转账、借贷本金、初始余额和估值不计入。负债账户按相反方向计算。',
                )}
              </p>
            </details>
          </>
        )}
      </section>
      {day && (
        <section className="panel calendar-detail">
          <small>
            {t('当日收支')} · {base}
          </small>
          <h2>{selected}</h2>
          {day.complete ? (
            <div className="daily-amounts">
              <div>
                <small>{t('收入')}</small>
                <strong className="income-text">{money(day.income, base)}</strong>
              </div>
              <div>
                <small>{t('支出')}</small>
                <strong className="danger-text">{money(day.expense, base)}</strong>
              </div>
            </div>
          ) : (
            <p className="notice warning">{t('缺少汇率')}</p>
          )}
          {detail.error ? (
            <Retry message={detail.error} retry={detail.retry} />
          ) : detail.loading ? (
            <p role="status">{t('正在刷新数据…')}</p>
          ) : detail.value?.items.length ? (
            detail.value.items.map((v) => (
              <article className="calendar-entry" key={v.id}>
                <div>
                  {v.name}
                  {v.notes && <small className="notes-display">{v.notes}</small>}
                </div>
                <div>
                  <strong className={v.direction === 'expense' ? 'danger-text' : 'income-text'}>
                    {v.direction === 'expense' ? '−' : '+'}
                    {money(v.amount, v.currency)}
                  </strong>
                  {v.converted === null && <small>{t('缺少汇率')}</small>}
                </div>
              </article>
            ))
          ) : (
            <p className="muted">{t('当天没有收支记录')}</p>
          )}
        </section>
      )}
    </div>
  );
}
