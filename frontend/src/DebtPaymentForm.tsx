import { MovementFields } from './MovementFields';
import {
  movementInput,
  incoming,
  debtOperations,
  type DebtOperation,
  type MovementInput,
} from './movement';
import { AccountPicker } from './AccountPicker';
import { useState, type FormEvent } from 'react';
import { type Position, money, positionAmount } from './api';
import { t as tr } from './i18n';
export type { DebtOperation } from './movement';
export const operationLabel = (operation: string) =>
  tr(
    (
      {
        borrow: '借入到账',
        lend: '借出付款',
        collect: '收款',
        repay: '还款',
        transfer: '账户转账',
      } as Record<string, string>
    )[operation] || operation,
  );
export function DebtPaymentForm({
  accounts,
  debts,
  initialAccount,
  initialDebt,
  initialOperation,
  busy,
  submit,
}: {
  accounts: Position[];
  debts: Position[];
  initialAccount?: string;
  initialDebt?: string;
  initialOperation?: DebtOperation;
  busy: boolean;
  submit: (value: MovementInput) => void;
}) {
  const [accountId, setAccount] = useState(initialAccount || accounts[0]?.id || '');
  const [debtId, setDebt] = useState(initialDebt || debts[0]?.id || '');
  const debt = debts.find((p) => p.id === debtId),
    account = accounts.find((p) => p.id === accountId);
  const operations = debtOperations(debt);
  const [chosen, setChosen] = useState<DebtOperation | undefined>(initialOperation);
  const operation = chosen && operations.includes(chosen) ? chosen : operations[0];
  function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (account && debt)
      submit(movementInput(new FormData(event.currentTarget), account, debt, operation));
  }
  if (!accounts.length || !debts.length)
    return <p>{tr('请先创建启用的资产账户和借入或借出债务。')}</p>;
  return (
    <form onSubmit={save} className="transfer-form">
      <div className="form-body">
        <label>
          {tr('债务 / 欠款项目')}
          <select
            name="targetId"
            value={debtId}
            onChange={(event) => {
              setDebt(event.target.value);
              setChosen(undefined);
            }}
          >
            {debts.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name} · {tr(p.side === 'asset' ? '借款（待收）' : '欠款（待还）')} ·{' '}
                {money(positionAmount(p), p.currency)}
              </option>
            ))}
          </select>
        </label>
        <label>
          {tr('操作')}
          <select
            name="operation"
            value={operation}
            onChange={(event) => setChosen(event.target.value as DebtOperation)}
          >
            {operations.map((value) => (
              <option key={value} value={value}>
                {operationLabel(value)}
              </option>
            ))}
          </select>
        </label>
        <label>
          {tr(incoming(operation) ? '收款账户' : '付款账户')}
          <AccountPicker
            name="sourceId"
            accounts={accounts}
            value={accountId}
            onChange={setAccount}
          />
        </label>
        {account && debt && (
          <MovementFields
            operation={operation}
            sourceId={account.id}
            sourceCurrency={account.currency}
            targetId={debt.id}
            targetCurrency={debt.currency}
          />
        )}
      </div>
      <button className="primary" disabled={busy || !account || !debt}>
        {busy ? tr('正在保存…') : operationLabel(operation)}
      </button>
    </form>
  );
}
