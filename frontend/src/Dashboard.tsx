import { useState } from 'react';
import {
  ArrowDownLeft,
  ArrowRight,
  ArrowUpRight,
  BadgeMinus,
  ChartNoAxesCombined,
  Eye,
  EyeOff,
  HandCoins,
  Landmark,
  Plus,
  Wallet,
} from 'lucide-react';
import { money, positionAmount, today, type Overview, type History, type User } from './api';
import { allOverviewCards } from './overview-cards';
import { NetWorthChart } from './NetWorthChart';
import { t } from './i18n';
import { recentRange, validTrendRange, type TrendRange } from './ledger-filters';

type Props = {
  data: Overview;
  user: User;
  range: TrendRange;
  setRange: (range: TrendRange) => void;
  open: (page: string, id?: string) => void;
  create: (kind: string) => void;
  settings: (section: string) => void;
  trendError: string;
  retryTrend: () => void;
  recentError: string;
  retryRecent: () => void;
};

const choices = [
  { kind: 'account', title: '新增账户', text: '银行卡、现金或信用卡', Icon: Wallet },
  { kind: 'asset', title: '新增独立资产', text: '房产、车辆或贵金属', Icon: Landmark },
  { kind: 'debt', title: '新增债务', text: '待还贷款或待收借款', Icon: HandCoins },
];

function StartLedger({ user, create }: Pick<Props, 'user' | 'create'>) {
  const available = choices.filter(({ kind }) => !user.hiddenMenus.includes(kind));
  return (
    <section className="panel ledger-start">
      <h2>{t('添加第一个项目')}</h2>
      <p className="muted">{t('先填当前余额，以后每次更新都能在这里看到净资产的变化。')}</p>
      <div>
        {available.map(({ kind, title, text, Icon }) => (
          <button key={kind} onClick={() => create(kind)}>
            <Icon size={22} aria-hidden="true" />
            <strong>{t(title)}</strong>
            <span>{t(text)}</span>
            <Plus size={17} aria-hidden="true" />
          </button>
        ))}
      </div>
    </section>
  );
}

function TrendPicker({ range, setRange }: Pick<Props, 'range' | 'setRange'>) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(range);
  const end = today();
  const valid = validTrendRange(draft, end);
  return (
    <>
      <div className="panel-title">
        <h2>{t('净资产轨迹')}</h2>
        <div className="range-options" role="group" aria-label={t('日期范围')}>
          {[30, 90].map((days) => (
            <button
              key={days}
              aria-pressed={!editing && range.days === days}
              onClick={() => {
                setEditing(false);
                setRange(recentRange(end, days));
              }}
            >
              {t(days === 30 ? '近 30 天' : '近 90 天')}
            </button>
          ))}
          <button
            aria-pressed={editing || !range.days}
            aria-expanded={editing}
            onClick={() => {
              setDraft(range);
              setEditing(!editing);
            }}
          >
            {t('自选')}
          </button>
        </div>
      </div>
      {editing && (
        <form
          className="trend-filter"
          onSubmit={(e) => {
            e.preventDefault();
            if (!valid) return;
            setRange({ from: draft.from, to: draft.to, grain: draft.grain });
            setEditing(false);
          }}
        >
          <label>
            {t('开始')}
            <input
              type="date"
              required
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
              required
              min={draft.from}
              max={end}
              value={draft.to}
              onChange={(e) => setDraft({ ...draft, to: e.target.value })}
            />
          </label>
          <select
            aria-label={t('统计粒度')}
            value={draft.grain}
            onChange={(e) => setDraft({ ...draft, grain: e.target.value })}
          >
            <option value="day">{t('日（最多366天）')}</option>
            <option value="week">{t('周（最多3年）')}</option>
            <option value="month">{t('月（最多10年）')}</option>
          </select>
          <button className="primary" disabled={!valid}>
            {t('应用')}
          </button>
          {!valid && <small role="alert">{t('请检查日期范围，或改用周、月统计。')}</small>}
        </form>
      )}
    </>
  );
}

function RecentRow({ entry, open }: { entry: History; open?: () => void }) {
  const delta = positionAmount(entry, entry.delta);
  const neutral = /^0(\.0+)?$/.test(delta);
  const down = delta.startsWith('-');
  const Icon = neutral ? ArrowRight : down ? ArrowUpRight : ArrowDownLeft;
  const content = (
    <>
      <span className="recent-direction">
        <Icon size={17} aria-hidden="true" />
      </span>
      <span className="recent-name">
        <strong>{entry.name}</strong>
        <small>{entry.time.replace('T', ' ').slice(5, 16)}</small>
      </span>
      <strong className={neutral ? '' : down ? 'danger-text' : 'income-text'}>
        {money(delta, entry.currency, true)}
      </strong>
    </>
  );
  return open ? (
    <button className="recent-row" onClick={open}>
      {content}
    </button>
  ) : (
    <div className="recent-row">{content}</div>
  );
}

export function Dashboard({
  data,
  user,
  range,
  setRange,
  open,
  create,
  settings,
  trendError,
  retryTrend,
  recentError,
  retryRecent,
}: Props) {
  const [masked, setMasked] = useState(() => {
    try {
      return localStorage.getItem('worthpath.mask') === 'on';
    } catch {
      return false;
    }
  });
  const cards = user.overviewCards ?? allOverviewCards;
  const visible = (key: string) => cards.includes(key);
  const canCreate =
    user.role !== 'readonly' && choices.some((c) => !user.hiddenMenus.includes(c.kind));
  const empty = data.items.length === 0;
  const metrics = [
    { key: 'net', title: '净资产', value: data.net, Icon: ChartNoAxesCombined },
    { key: 'assets', title: '总资产', value: data.assets, Icon: Wallet },
    { key: 'liabilities', title: '总负债', value: data.liabilities, Icon: BadgeMinus },
  ].filter((m) => visible(m.key));
  const canHistory = !user.hiddenMenus.includes('history');
  const fxDates = [
    ...new Set(
      data.items
        .filter((i) => i.currency !== data.baseCurrency && i.rateDate)
        .map((i) => i.rateDate),
    ),
  ];
  if (!cards.length)
    return (
      <section className="panel">
        <p>{t('尚未选择总览卡片')}</p>
        <button className="text" onClick={() => settings('display')}>
          {t('设置显示卡片')}
        </button>
      </section>
    );
  const toggle = (
    <button
      className="icon mask-action"
      aria-pressed={masked}
      aria-label={t(masked ? '显示总览金额' : '隐藏总览金额')}
      title={t(masked ? '显示总览金额' : '隐藏总览金额')}
      onClick={() => {
        setMasked(!masked);
        try {
          localStorage.setItem('worthpath.mask', masked ? 'off' : 'on');
        } catch {
          /* session only */
        }
      }}
    >
      {masked ? <EyeOff size={17} /> : <Eye size={17} />}
    </button>
  );
  return (
    <div className="dashboard">
      {!data.complete && (
        <div role="status" className="notice warning">
          {data.missing.length > 0 && (
            <>
              {t('缺少')}
              {data.missing.join('、')} {t('到')}
              {data.baseCurrency}
              {t('的汇率。以下仅展示已能换算的部分，不能作为完整总额。')}
              <button className="text" onClick={() => settings('rates')}>
                {t('设置汇率')}
              </button>
            </>
          )}
          {!!data.missingValuations?.length && (
            <div>
              {t('待估值')} · {data.missingValuations.map((p) => p.name).join('、')} ·{' '}
              {t('缺少报价，当前总额不完整。')}
            </div>
          )}
        </div>
      )}
      {metrics.length > 0 ? (
        <section className="balance-strip" aria-label={t('资产总览')}>
          {metrics.map(({ key, title, value, Icon }, i) => (
            <div key={key} className={'balance-stat stat-' + key}>
              <div className="stat-title">
                <Icon size={17} aria-hidden="true" />
                {t(title)}
                {!data.complete && t('（部分）')}
                {i === 0 && toggle}
              </div>
              <strong className={!masked && value.startsWith('-') ? 'danger-text' : undefined}>
                {masked ? '••••••' : money(value, data.baseCurrency)}
              </strong>
            </div>
          ))}
        </section>
      ) : (
        <div className="mask-only">
          {toggle}
          {t(masked ? '显示总览金额' : '隐藏总览金额')}
        </div>
      )}
      {empty && canCreate && <StartLedger user={user} create={create} />}
      {empty && !canCreate && <section className="panel muted">{t('暂无可见项目')}</section>}
      {!empty && !masked && (
        <>
          <div className="insights">
            {(visible('trend') || visible('attribution')) && (
              <section className="panel trend-panel">
                <TrendPicker range={range} setRange={setRange} />
                {trendError ? (
                  <div className="reload-note" role="alert">
                    {t(trendError)}
                    <button className="text" onClick={retryTrend}>
                      {t('重试')}
                    </button>
                  </div>
                ) : (
                  <>
                    {visible('trend') && (
                      <NetWorthChart
                        focusNet
                        rows={data.trend}
                        base={data.baseCurrency}
                        from={range.days ? data.trend[0]?.date : range.from}
                        to={range.to}
                      />
                    )}
                    {visible('attribution') && data.trend.length > 0 && (
                      <details className="attribution" open={!visible('trend')}>
                        <summary>{t('变化归因')}</summary>
                        <div className="table-wrap">
                          <table>
                            <thead>
                              <tr>
                                <th>{t('日期')}</th>
                                <th>{t('余额 / 估值变化')}</th>
                                <th>{t('汇率变化')}</th>
                                <th>{t('净资产')}</th>
                              </tr>
                            </thead>
                            <tbody>
                              {data.trend.slice(-10).map((r) => (
                                <tr key={r.date}>
                                  <td>{r.date}</td>
                                  <td>
                                    {r.balanceChange == null
                                      ? '—'
                                      : money(r.balanceChange, data.baseCurrency)}
                                  </td>
                                  <td>
                                    {r.fxChange == null
                                      ? '—'
                                      : money(r.fxChange, data.baseCurrency)}
                                  </td>
                                  <td>
                                    {r.complete ? money(r.net, data.baseCurrency) : t('汇率不完整')}
                                  </td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                      </details>
                    )}
                  </>
                )}
              </section>
            )}
            {visible('recent') && (
              <section className="panel recent-panel">
                <div className="panel-title">
                  <h2>{t('最近变化')}</h2>
                  {canHistory && (
                    <button className="text" onClick={() => open('history')}>
                      {t('查看全部')} <ArrowRight size={14} />
                    </button>
                  )}
                </div>
                {recentError ? (
                  <div className="reload-note" role="alert">
                    {t(recentError)}
                    <button className="text" onClick={retryRecent}>
                      {t('重试')}
                    </button>
                  </div>
                ) : data.recent.length ? (
                  data.recent
                    .slice(0, 6)
                    .map((h) => (
                      <RecentRow
                        entry={h}
                        key={h.id}
                        open={
                          user.hiddenMenus.includes(h.kind)
                            ? undefined
                            : () => open(h.kind, h.positionId)
                        }
                      />
                    ))
                ) : (
                  <p className="muted">{t('暂无变化记录')}</p>
                )}
              </section>
            )}
          </div>
          {fxDates.length > 0 && (
            <p className="fx-caption">
              {t('本位币')}
              {data.baseCurrency} {t('· 汇率日期：')}
              {fxDates.join(' / ')}{' '}
              {t('· 每日尝试更新，失败保留已有数据；旧日期汇率可能产生换算偏差。')}
            </p>
          )}
        </>
      )}
    </div>
  );
}
