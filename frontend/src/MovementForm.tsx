import { useEffect, useState } from 'react';
import { Plus } from 'lucide-react';
import { readView, type Position } from './api';
import { t } from './i18n';
import { DebtPaymentForm } from './DebtPaymentForm';
import { TransferForm } from './TransferForm';
import type { MovementInput, DebtOperation } from './movement';

export type MovementStart = {
  kind: 'transfer' | 'debt-payment';
  p?: Position;
  operation?: DebtOperation;
};

type Props = {
  start: MovementStart;
  hiddenMenus: string[];
  busy: boolean;
  report: (error: unknown) => void;
  create: (kind: 'account' | 'debt', resume: MovementStart) => void;
  submit: (input: MovementInput) => void;
};

export function MovementForm({ start, hiddenMenus, busy, report, create, submit }: Props) {
  const [mode, setMode] = useState(start.kind);
  const [positions, setPositions] = useState<Position[] | null>(null);
  const [error, setError] = useState('');
  const [retry, setRetry] = useState(0);
  useEffect(() => {
    setError('');
    return readView<Position[]>('/positions', setPositions, (error) => {
      if (error.status === 401) report(error);
      else setError(error.message);
    });
  }, [retry]);

  if (error)
    return (
      <div className="reload-note" role="alert">
        {t(error)}
        <button className="secondary" onClick={() => setRetry((n) => n + 1)}>
          {t('重试')}
        </button>
      </div>
    );
  if (!positions) return <p role="status">{t('正在刷新数据…')}</p>;

  const active = positions.filter((p) => !p.archived && !hiddenMenus.includes(p.kind));
  const accounts = active.filter((p) => p.kind === 'account');
  const payers = accounts.filter((p) => p.side === 'asset');
  const debts = active.filter(
    (p) => p.kind === 'debt' || (p.kind === 'account' && p.side === 'liability'),
  );
  const current = active.find((p) => p.id === start.p?.id);
  const linked = current?.outgoing?.find((link) => payers.some((p) => p.id === link.targetId));
  const missing =
    mode === 'transfer'
      ? accounts.length < 2
        ? 'account'
        : null
      : !payers.length
        ? 'account'
        : !debts.length
          ? 'debt'
          : null;
  return (
    <>
      <div className="range-options movement-tabs" role="group" aria-label={t('资金往来')}>
        <button
          type="button"
          aria-pressed={mode === 'transfer'}
          disabled={busy}
          onClick={() => setMode('transfer')}
        >
          {t('账户转账')}
        </button>
        <button
          type="button"
          aria-pressed={mode === 'debt-payment'}
          disabled={busy}
          onClick={() => setMode('debt-payment')}
        >
          {t('还款 / 借贷')}
        </button>
      </div>
      {missing ? (
        <div className="missing-movement">
          <p className="muted">
            {t(
              mode === 'transfer'
                ? '请先创建至少两个启用中的账户。隐藏账户需验证密码后才能选择。'
                : missing === 'account'
                  ? '请先添加启用的资产账户作为付款账户。'
                  : '请先添加债务或信用卡、贷款账户。',
            )}
          </p>
          {hiddenMenus.includes(missing) ? (
            <p>{t('请在设置中显示对应的菜单')}</p>
          ) : (
            <button
              className="primary"
              onClick={() => create(missing, { ...start, kind: mode, p: current ?? accounts[0] })}
            >
              <Plus size={16} />
              {t(missing === 'account' ? '新增账户' : '新增债务')}
            </button>
          )}
          {missing === 'debt' && !hiddenMenus.includes('account') && (
            <button
              className="secondary"
              onClick={() => create('account', { ...start, kind: mode })}
            >
              {t('新增账户')}
            </button>
          )}
        </div>
      ) : mode === 'transfer' ? (
        <TransferForm
          accounts={accounts}
          busy={busy}
          initialSourceId={current?.kind === 'account' ? current.id : undefined}
          submit={submit}
        />
      ) : (
        <DebtPaymentForm
          accounts={payers}
          debts={debts}
          busy={busy}
          initialAccount={
            current?.kind === 'account' && current.side === 'asset' ? current.id : linked?.targetId
          }
          initialDebt={debts.find((p) => p.id === current?.id)?.id}
          initialOperation={start.operation}
          submit={submit}
        />
      )}
    </>
  );
}
