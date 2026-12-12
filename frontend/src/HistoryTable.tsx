import { useState } from 'react';
import { ChevronDown } from 'lucide-react';
import { displayTime, money, positionAmount, type History } from './api';
import { Empty } from './Empty';
import { t } from './i18n';

const reasons: Record<string, string> = {
  initial: '初始记录',
  scheduled_expense: '计划支出',
  balance: '余额更新',
  valuation: '估值更新',
  repayment: '还款',
  correction: '更正',
  transfer_out: '转账转出',
  transfer_in: '转账到账',
  loan_borrow: '借入到账',
  loan_lend: '借出付款',
  loan_collect: '收回借款',
  loan_repay: '偿还债务',
};

type Props = {
  rows: History[];
  filtered?: boolean;
  hiddenMenus?: string[];
  open?: (item: History) => void;
  correct?: (item: History) => void;
  remove?: (item: History) => void;
  busy?: boolean;
};

export function HistoryTable({
  rows,
  filtered,
  hiddenMenus = [],
  open,
  correct,
  remove,
  busy,
}: Props) {
  const [expanded, setExpanded] = useState<string | null>(null);
  if (!rows.length && filtered) return <p className="muted">{t('没有符合筛选条件的记录')}</p>;
  if (!rows.length)
    return (
      <Empty title={t('暂无变化记录')} body={t('添加项目或更新金额后，历史会自动保存在这里。')} />
    );
  return (
    <div className="table-wrap ledger-rows">
      <table>
        <thead>
          <tr>
            <th>{t('项目 / 日期')}</th>
            <th className="record-amount">{t('变更前')}</th>
            <th className="record-amount">{t('变更后')}</th>
            <th className="record-amount">{t('变化额')}</th>
            <th className="notes-cell">{t('备注')}</th>
            {correct && <th className="record-actions">{t('操作')}</th>}
          </tr>
        </thead>
        <tbody>
          {rows.map((h) => {
            const delta = positionAmount(h, h.delta);
            const negative = delta.startsWith('-');
            const large = [h.before, h.after, h.delta].some(
              (value) => money(value, h.currency).length > 17,
            );
            const unchanged = /^0([.]0+)?$/.test(delta);
            const paired = h.reason.startsWith('transfer_') || h.reason.startsWith('loan_');
            const active = expanded === h.id;
            return (
              <tr key={h.id} className={active ? 'expanded' : undefined}>
                <td className="record-name">
                  {open && !hiddenMenus.includes(h.kind) ? (
                    <button className="text" onClick={() => open(h)}>
                      {h.name}
                    </button>
                  ) : (
                    <strong>{h.name}</strong>
                  )}
                  <small>
                    {displayTime(h.time)} · {t(reasons[h.reason] ?? h.reason)}
                  </small>
                </td>
                <td className="record-balance" data-label={t('变更前')}>
                  {money(positionAmount(h, h.before), h.currency)}
                </td>
                <td className="record-balance" data-label={t('变更后')}>
                  {money(positionAmount(h, h.after), h.currency)}
                </td>
                <td
                  className={
                    'record-delta ' +
                    (large ? 'large-change ' : '') +
                    (unchanged ? '' : negative ? 'danger-text' : 'income-text')
                  }
                >
                  <span>{money(delta, h.currency, true)}</span>
                  <button
                    type="button"
                    className="breakdown-toggle"
                    aria-expanded={active}
                    aria-label={
                      t(active ? '收起明细' : '查看明细') +
                      ' · ' +
                      h.name +
                      ' · ' +
                      displayTime(h.time)
                    }
                    onClick={() => setExpanded(active ? null : h.id)}
                  >
                    <ChevronDown size={16} aria-hidden="true" />
                  </button>
                </td>
                <td className={'notes-cell' + (h.notes ? '' : ' no-note')}>{h.notes || '—'}</td>
                {correct && (
                  <td className="record-actions">
                    <button className="text" disabled={busy} onClick={() => correct(h)}>
                      {t(paired ? '修改资金往来' : '更正')}
                    </button>
                    {remove && (
                      <button
                        className="text danger-text"
                        disabled={busy}
                        onClick={() => remove(h)}
                      >
                        {t('删除')}
                      </button>
                    )}
                  </td>
                )}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
