import { MovementFields } from './MovementFields';
import { movementInput, type MovementInput } from './movement';
import { AccountPicker } from './AccountPicker';
import { t as tr } from './i18n';
import { useState, type FormEvent } from 'react';
import { type Position } from './api';
export function TransferForm({
  accounts,
  busy,
  submit,
  initialSourceId,
}: {
  accounts: Position[];
  busy: boolean;
  submit: (data: MovementInput) => void;
  initialSourceId?: string;
}) {
  const [sourceId, setSource] = useState(initialSourceId || accounts[0]?.id || ''),
    [targetId, setTarget] = useState(
      accounts.find((p) => p.id !== (initialSourceId || accounts[0]?.id))?.id || '',
    );
  const source = accounts.find((p) => p.id === sourceId),
    target = accounts.find((p) => p.id === targetId);
  function save(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (source && target)
      submit(movementInput(new FormData(e.currentTarget), source, target, 'transfer'));
  }
  if (accounts.length < 2)
    return <p>{tr('请先创建至少两个启用中的账户。隐藏账户需验证密码后才能选择。')}</p>;
  return (
    <form onSubmit={save} className="transfer-form">
      <div className="form-body">
        <p className="muted">{tr('转账会同时更新双方余额，余额不足时允许透支。')}</p>
        <label>
          {tr('转出账户')}
          <AccountPicker
            name="sourceId"
            accounts={accounts}
            value={sourceId}
            onChange={(id) => {
              setSource(id);
              if (targetId === id) setTarget(accounts.find((p) => p.id !== id)?.id || '');
            }}
          />
        </label>
        <label>
          {tr('转入账户')}
          <AccountPicker
            name="targetId"
            accounts={accounts}
            value={targetId}
            onChange={setTarget}
            excludeId={sourceId}
          />
        </label>
        {source && target && (
          <MovementFields
            operation="transfer"
            sourceId={source.id}
            sourceCurrency={source.currency}
            targetId={target.id}
            targetCurrency={target.currency}
          />
        )}
      </div>
      <button className="primary" disabled={busy || !source || !target || sourceId === targetId}>
        {busy ? tr('正在转账…') : tr('确认转账')}
      </button>
    </form>
  );
}
