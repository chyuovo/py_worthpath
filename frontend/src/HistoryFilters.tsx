import { useEffect, useState } from 'react';
import { SlidersHorizontal } from 'lucide-react';
import { readView, today, type Position } from './api';
import { allHistory, historyDates, type HistoryFilter } from './ledger-filters';
import { t } from './i18n';

const ranges = [
  [0, '全部日期'],
  [1, '今天'],
  [7, '近 7 天'],
  [30, '近 30 天'],
] as const;

export function HistoryFilters({
  kind,
  setKind,
  filter,
  apply,
  report,
}: {
  kind: 'history' | 'transfers';
  setKind: (kind: 'history' | 'transfers') => void;
  filter: HistoryFilter;
  apply: (filter: HistoryFilter) => void;
  report: (error: unknown) => void;
}) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(filter);
  const [options, setOptions] = useState<Position[]>([]);
  const [error, setError] = useState('');
  const [retry, setRetry] = useState(0);
  const needsProjectName = !!filter.positionId && !options.some((p) => p.id === filter.positionId);
  const needsOptions = editing || needsProjectName;
  useEffect(() => {
    if (!needsOptions) return;
    setError('');
    return readView<Position[]>('/positions', setOptions, (error) => {
      if (error.status === 401) report(error);
      else setError(error.message);
    });
  }, [needsOptions, retry]);
  const active = Object.values(filter).some(Boolean);
  const end = today();
  function submit(value: HistoryFilter) {
    apply(value);
    setEditing(false);
  }
  return (
    <div className="record-filter">
      <div className="record-toolbar">
        <div className="range-options" role="group" aria-label={t('变化记录')}>
          <button onClick={() => setKind('history')} aria-pressed={kind === 'history'}>
            {t('金额变化')}
          </button>
          <button onClick={() => setKind('transfers')} aria-pressed={kind === 'transfers'}>
            {t('资金往来')}
          </button>
        </div>
        <button
          className="secondary"
          aria-expanded={editing}
          onClick={() => {
            setDraft(filter);
            setEditing(!editing);
          }}
        >
          <SlidersHorizontal size={15} />
          {t('筛选')}
        </button>
      </div>
      {active && !editing && (
        <div className="active-filters">
          <span>
            {options.find((p) => p.id === filter.positionId)?.name ||
              (filter.positionId ? t('已选项目') : t('全部项目'))}
          </span>
          <span>{[filter.from || t('最早'), filter.to || t('今天')].join(' – ')}</span>
          <button className="text" onClick={() => submit(allHistory)}>
            {t('重置筛选')}
          </button>
        </div>
      )}
      {editing && (
        <>
          <div className="range-options history-periods" role="group" aria-label={t('日期范围')}>
            {ranges.map(([days, label]) => {
              const dates = historyDates(end, days);
              return (
                <button
                  type="button"
                  key={days}
                  aria-pressed={draft.from === dates.from && draft.to === dates.to}
                  onClick={() => setDraft({ ...draft, ...dates })}
                >
                  {t(label)}
                </button>
              );
            })}
          </div>
          <form
            className="history-filter-form"
            onSubmit={(e) => {
              e.preventDefault();
              submit(draft);
            }}
          >
            <label>
              {t('项目')}
              <select
                value={draft.positionId}
                onChange={(e) => setDraft({ ...draft, positionId: e.target.value })}
              >
                <option value="">{t('全部项目')}</option>
                {draft.positionId && !options.some((p) => p.id === draft.positionId) && (
                  <option value={draft.positionId}>{t('已选项目')}</option>
                )}
                {options.map((p) => (
                  <option value={p.id} key={p.id}>
                    {p.name} · {p.currency}
                    {p.archived && t(' · 已归档')}
                  </option>
                ))}
              </select>
            </label>
            <label>
              {t('开始')}
              <input
                type="date"
                min="1900-01-01"
                max={draft.to || end}
                value={draft.from}
                onChange={(e) => setDraft({ ...draft, from: e.target.value })}
              />
            </label>
            <label>
              {t('结束')}
              <input
                type="date"
                min={draft.from || '1900-01-01'}
                max={end}
                value={draft.to}
                onChange={(e) => setDraft({ ...draft, to: e.target.value })}
              />
            </label>
            <div className="actions">
              <button className="text" type="button" onClick={() => submit(allHistory)}>
                {t('重置筛选')}
              </button>
              <button className="primary">{t('应用')}</button>
            </div>
            {error && (
              <p role="alert">
                {t(error)}{' '}
                <button className="text" type="button" onClick={() => setRetry((v) => v + 1)}>
                  {t('重试')}
                </button>
              </p>
            )}
          </form>
        </>
      )}
    </div>
  );
}
