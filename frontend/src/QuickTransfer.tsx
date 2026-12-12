import { movementInput, positiveAmount, type MovementInput } from './movement';
import { FeeField } from './LedgerFields';
import { money, positionAmount, type Position } from './api';
import { t as tr } from './i18n';
export function QuickTransfer({
  source,
  target,
  busy,
  changeSource,
  changeTarget,
  submit,
  actionLabel,
  repayment,
}: {
  source: Position;
  target: Position;
  busy: boolean;
  changeSource?: () => void;
  changeTarget?: () => void;
  submit: (data: MovementInput) => void;
  actionLabel?: string;
  repayment?: boolean;
}) {
  const same = source.currency === target.currency;
  return (
    <form
      className="quick-transfer-form"
      onSubmit={(e) => {
        e.preventDefault();
        submit(
          movementInput(
            new FormData(e.currentTarget),
            source,
            target,
            repayment ? 'repay' : 'transfer',
          ),
        );
      }}
    >
      {!repayment && (
        <div className="quick-transfer-pair">
          <div>
            <small>{tr('转出账户')}</small>
            <strong>{source.name}</strong>
            <span>{money(positionAmount(source), source.currency)}</span>
            <button type="button" className="text" disabled={busy} onClick={changeSource}>
              {tr('重选')}
            </button>
          </div>
          <span aria-hidden="true">→</span>
          <div>
            <small>{tr('转入账户')}</small>
            <strong>{target.name}</strong>
            <span>{money(positionAmount(target), target.currency)}</span>
            <button type="button" className="text" disabled={busy} onClick={changeTarget}>
              {tr('重选')}
            </button>
          </div>
        </div>
      )}
      <label>
        {tr(repayment ? '还款金额（' : '转出金额（')}
        {source.currency}）
        <input
          name="amount"
          required
          inputMode="decimal"
          pattern={positiveAmount}
          disabled={busy}
          autoFocus
        />
      </label>
      {!same && (
        <label>
          {tr(repayment ? '欠款减少金额（' : '实际到账（')}
          {target.currency}）
          <input
            name="received"
            required
            inputMode="decimal"
            pattern={positiveAmount}
            disabled={busy}
          />
        </label>
      )}
      {repayment && <FeeField repayment currency={source.currency} busy={busy} />}
      <p className="muted">
        {tr(repayment ? '优惠只影响付款账户，不能超过还款金额。' : '按当前时间记录，手续费为 0。')}
      </p>
      <button className="primary" disabled={busy}>
        {busy ? tr('正在保存…') : actionLabel || tr('确认转账')}
      </button>
    </form>
  );
}
