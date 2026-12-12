import { useState } from 'react';
import { CalendarDays, Plus, Play } from 'lucide-react';
import {
  api,
  displayTime,
  money,
  nowMinute,
  plainDecimal,
  uncertainResult,
  type Position,
} from './api';
import { AccountPicker } from './AccountPicker';
import { Empty } from './Empty';
import { OptionalNote } from './LedgerFields';
import { Modal } from './Modal';
import { positiveAmount } from './movement';
import { showToast } from './Toast';
import { t } from './i18n';

export type Plan = {
  id: string;
  name: string;
  operation: 'expense' | 'transfer';
  amount: string;
  nextAt: string;
  intervalDays: number;
  enabled: boolean;
  completed: boolean;
  sourceId: string;
  targetId: string | null;
  received: string;
  notes: string;
};
type Props = {
  rows: Plan[];
  accounts: Position[];
  readOnly: boolean;
  refresh: () => void;
  report: (error: unknown) => void;
  createAccount?: () => void;
};
type ScheduleInput = Omit<Plan, 'id' | 'enabled' | 'completed'>;
type EditorProps = Pick<Props, 'accounts' | 'createAccount'> & {
  plan: Plan | null;
  busy: boolean;
  cancel: () => void;
  submit: (body: ScheduleInput) => void;
};

function ScheduleEditor({ accounts, plan, busy, cancel, submit, createAccount }: EditorProps) {
  const [operation, setOperation] = useState(plan?.operation ?? 'expense');
  const [source, setSource] = useState(plan?.sourceId ?? '');
  const [target, setTarget] = useState(plan?.targetId ?? '');
  const [amount, setAmount] = useState(plainDecimal(plan?.amount ?? ''));
  const [startedAt] = useState(nowMinute);
  const transfer = operation === 'transfer';
  const sources = transfer ? accounts : accounts.filter((p) => p.side === 'asset');
  const payer = sources.find((p) => p.id === source) ?? sources[0];
  const payee = transfer
    ? accounts.find((p) => p.id === target && target !== payer?.id)
    : undefined;
  const missing = !payer || (transfer && accounts.length < 2);
  const same = payer?.currency === payee?.currency;
  return (
    <Modal title={t(plan ? '修改计划' : '添加计划')} close={() => !busy && cancel()}>
      <form
        className="entry-form schedule-form"
        onSubmit={(event) => {
          event.preventDefault();
          if (!payer || (transfer && !payee) || busy) return;
          const data = new FormData(event.currentTarget);
          submit({
            name: String(data.get('name')).trim(),
            operation,
            sourceId: payer.id,
            targetId: payee?.id ?? null,
            amount,
            received: !transfer ? '0' : same ? amount : String(data.get('received')),
            nextAt: String(data.get('nextAt')),
            intervalDays: Number(data.get('intervalDays')),
            notes: String(data.get('notes') ?? ''),
          });
        }}
      >
        <div className="form-body">
          <label>
            {t('计划名称')}
            <input name="name" required autoFocus maxLength={100} defaultValue={plan?.name} />
          </label>
          <label>
            {t('操作')}
            <select
              value={operation}
              onChange={(event) => {
                setOperation(event.target.value as Plan['operation']);
                setTarget('');
              }}
            >
              <option value="expense">{t('支出')}</option>
              <option value="transfer">{t('转账')}</option>
            </select>
          </label>
          {missing ? (
            <div className="missing-movement">
              <p className="muted">
                {t(
                  transfer
                    ? '请先创建至少两个启用中的账户。隐藏账户需验证密码后才能选择。'
                    : '请先添加启用的资产账户作为付款账户。',
                )}
              </p>
              {createAccount ? (
                <button disabled={busy} className="secondary" type="button" onClick={createAccount}>
                  <Plus size={16} />
                  {t('新增账户')}
                </button>
              ) : (
                <p>{t('请在设置中显示对应的菜单')}</p>
              )}
            </div>
          ) : (
            <>
              <label>
                {t('付款账户')}
                <AccountPicker
                  name="sourceId"
                  accounts={sources}
                  value={payer.id}
                  onChange={(id) => {
                    setSource(id);
                    if (target === id) setTarget('');
                  }}
                />
              </label>
              {transfer && (
                <label>
                  {t('转入账户')}
                  <AccountPicker
                    name="targetId"
                    accounts={accounts}
                    value={payee?.id ?? ''}
                    onChange={setTarget}
                    excludeId={payer.id}
                  />
                </label>
              )}
            </>
          )}
          <label>
            {t('金额')}
            {payer ? ' · ' + payer.currency : ''}
            <input
              name="amount"
              inputMode="decimal"
              required
              pattern={positiveAmount}
              value={amount}
              onChange={(event) => setAmount(event.target.value)}
            />
          </label>
          {payee && !same && (
            <label>
              {t('实际到账')} · {payee.currency}
              <input
                key={payer.id + payee.id}
                name="received"
                required
                inputMode="decimal"
                pattern={positiveAmount}
                defaultValue={
                  plan && plan.sourceId === payer.id && plan.targetId === payee.id
                    ? plainDecimal(plan.received)
                    : ''
                }
              />
            </label>
          )}
          <label>
            {t(plan ? '下次执行时间' : '首次执行时间')} (UTC+8)
            <input
              name="nextAt"
              type="datetime-local"
              min="1900-01-01T00:00"
              required
              defaultValue={plan?.nextAt ?? startedAt}
            />
          </label>
          <label>
            {t('重复间隔（天，0为仅一次）')}
            <input
              name="intervalDays"
              type="number"
              inputMode="numeric"
              min="0"
              max="3650"
              required
              defaultValue={plan?.intervalDays ?? 30}
            />
          </label>
          <OptionalNote initial={plan?.notes} />
        </div>
        <div className="modal-actions">
          <button type="button" className="secondary" disabled={busy} onClick={cancel}>
            {t('取消')}
          </button>
          <button className="primary" disabled={busy || missing || (transfer && !payee)}>
            {t(busy ? '正在保存…' : '保存计划')}
          </button>
        </div>
      </form>
    </Modal>
  );
}

export function SchedulePanel({ rows, accounts, readOnly, refresh, report, createAccount }: Props) {
  const [edit, setEdit] = useState<Plan | null>();
  const [deleting, setDeleting] = useState<Plan>();
  const [busy, setBusy] = useState(false);
  const available = accounts.filter((p) => !p.archived);
  const byId = new Map(accounts.map((p) => [p.id, p]));
  const noAccounts = available.length === 0;
  async function act(work: () => Promise<unknown>, success = '') {
    if (busy || readOnly) return;
    setBusy(true);
    try {
      await work();
      setEdit(undefined);
      setDeleting(undefined);
      if (success) showToast(t(success), 'success');
      refresh();
    } catch (error) {
      if (uncertainResult(error)) {
        setEdit(undefined);
        setDeleting(undefined);
        showToast(t('操作结果未确认，请先核对计划列表再决定是否重试。'), 'error');
        refresh();
      } else report(error);
    } finally {
      setBusy(false);
    }
  }
  async function run() {
    const result = await api<{ executed: number; errors: { message: string }[]; hasMore: boolean }>(
      '/schedules/run',
      'POST',
      {},
    );
    showToast(
      t('已执行') +
        ' ' +
        result.executed +
        (result.hasMore ? ' · ' + t('仍有到期计划，请再次执行') : ''),
      'success',
    );
    if (result.errors.length) showToast(t(result.errors[0].message), 'error');
  }
  return (
    <div className="schedule-panel">
      <p className="muted">
        {t('打开账户页或手动执行时，最多补记 20 项到期计划。仅记录账本，不实际划转资金。')}
      </p>
      {!readOnly && (
        <div className="actions">
          {noAccounts ? (
            createAccount && (
              <button type="button" className="primary" disabled={busy} onClick={createAccount}>
                <Plus size={16} />
                {t('新增账户')}
              </button>
            )
          ) : (
            <button type="button" className="primary" disabled={busy} onClick={() => setEdit(null)}>
              <Plus size={16} />
              {t('添加计划')}
            </button>
          )}
          {rows.some((row) => row.enabled && !row.completed) && (
            <button className="secondary" disabled={busy} onClick={() => void act(run)}>
              <Play size={15} />
              {t('执行到期计划')}
            </button>
          )}
        </div>
      )}
      {!rows.length && (
        <Empty
          title={t('暂无定时计划')}
          body={t(
            readOnly
              ? '暂无记录'
              : noAccounts
                ? createAccount
                  ? '请先添加启用的资产账户作为付款账户。'
                  : '请在设置中显示对应的菜单'
                : '可添加定期支出或账户转账。',
          )}
        />
      )}
      {rows.map((plan) => {
        const payer = byId.get(plan.sourceId);
        const payee = plan.targetId ? byId.get(plan.targetId) : undefined;
        const unavailable =
          !payer || payer.archived || (!!plan.targetId && (!payee || payee.archived));
        return (
          <article className="schedule-row" key={plan.id}>
            <div className="plan-summary">
              <strong>{plan.name}</strong>
              <span>
                {payer?.name} {payee && ' → ' + payee.name}
              </span>
              <small>
                <CalendarDays size={14} /> {displayTime(plan.nextAt)} ·{' '}
                {plan.intervalDays
                  ? t('每') + ' ' + plan.intervalDays + ' ' + t('天')
                  : t('仅一次')}
              </small>
            </div>
            <div className="plan-amount">
              <strong className={plan.operation === 'expense' ? 'danger-text' : undefined}>
                {money(plan.amount, payer?.currency ?? '')}
              </strong>
              {payee && payer?.currency !== payee.currency && (
                <small>
                  {t('实际到账')} {money(plan.received, payee.currency)}
                </small>
              )}
              <small>{t(plan.completed ? '已完成' : plan.enabled ? '启用' : '已暂停')}</small>
            </div>
            {!readOnly && (
              <div className="actions">
                {!plan.completed && (
                  <>
                    <button
                      className="text"
                      disabled={busy || unavailable}
                      onClick={() => setEdit(plan)}
                    >
                      {t('修改计划')}
                    </button>
                    <button
                      className="text"
                      disabled={busy || (!plan.enabled && unavailable)}
                      onClick={() =>
                        void act(() =>
                          api('/schedules/' + plan.id, 'PATCH', { enabled: !plan.enabled }),
                        )
                      }
                    >
                      {t(plan.enabled ? '暂停' : '启用')}
                    </button>
                  </>
                )}
                <button
                  className="text danger-text"
                  disabled={busy}
                  onClick={() => setDeleting(plan)}
                >
                  {t('删除')}
                </button>
              </div>
            )}
            {unavailable && !plan.completed && <small>{t('关联账户不可用，请先恢复账户。')}</small>}
          </article>
        );
      })}
      {!readOnly && edit !== undefined && (
        <ScheduleEditor
          accounts={available}
          plan={edit}
          createAccount={createAccount}
          busy={busy}
          cancel={() => setEdit(undefined)}
          submit={(body) =>
            void act(
              () => api(edit ? '/schedules/' + edit.id : '/schedules', edit ? 'PUT' : 'POST', body),
              '计划已保存',
            )
          }
        />
      )}
      {!readOnly && deleting && (
        <Modal title={t('删除计划')} close={() => !busy && setDeleting(undefined)}>
          <p>{deleting.name}</p>
          <p className="muted">{t('删除后不再执行此计划，已记入的历史记录会保留。')}</p>
          <div className="modal-actions">
            <button
              className="secondary"
              autoFocus
              disabled={busy}
              onClick={() => setDeleting(undefined)}
            >
              {t('取消')}
            </button>
            <button
              className="danger"
              disabled={busy}
              onClick={() =>
                void act(() => api('/schedules/' + deleting.id, 'DELETE'), '计划已删除')
              }
            >
              {t('确认删除')}
            </button>
          </div>
        </Modal>
      )}
    </div>
  );
}
