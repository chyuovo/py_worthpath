import { useState } from 'react';
import { nowMinute, plainDecimal, type Transfer } from './api';
import { t } from './i18n';
import { type MovementOperation, positiveAmount } from './movement';
import { FeeField, OptionalNote } from './LedgerFields';

type Pair = Pick<Transfer, 'sourceId' | 'targetId' | 'sourceCurrency' | 'targetCurrency'>;
type Fields = Pair & { operation: MovementOperation; original?: Transfer };

export function MovementFields({
  sourceId,
  targetId,
  sourceCurrency,
  targetCurrency,
  operation,
  original,
}: Fields) {
  const transfer = operation === 'transfer';
  const repayment = operation === 'repay';
  const same = sourceCurrency === targetCurrency;
  const [amount, setAmount] = useState(() => plainDecimal(original?.amount ?? ''));
  const fee = plainDecimal(original?.fee ?? '0');
  const pair = [operation, sourceId, targetId].join(':');
  return (
    <>
      <div className={same ? 'same-currency' : 'form-columns'}>
        <label>
          {t(transfer ? '转出金额' : '本次账户金额')} ({sourceCurrency})
          <input
            name="amount"
            required
            inputMode="decimal"
            pattern={positiveAmount}
            value={amount}
            onChange={(e) => setAmount(e.target.value)}
          />
        </label>
        {same ? (
          <small className="muted">
            {t(transfer ? '实际到账' : '本次债务本金')} ·{' '}
            {amount
              ? amount + ' ' + targetCurrency
              : t(transfer ? '与转出金额相同' : '与账户金额相同')}
            <input type="hidden" name="received" value={amount} />
          </small>
        ) : (
          <label>
            {t(transfer ? '实际到账' : '本次债务本金')} ({targetCurrency})
            <input
              name="received"
              key={pair}
              required
              inputMode="decimal"
              pattern={positiveAmount}
              defaultValue={original && plainDecimal(original.received)}
            />
          </label>
        )}
      </div>
      {!same && transfer && (
        <p className="notice warning">
          {t('跨币种请填写银行实际到账金额；本次转账不修改公共参考汇率。')}
        </p>
      )}
      <FeeField key={pair} repayment={repayment} currency={sourceCurrency} fee={fee} />
      {!transfer && (
        <p className="muted">
          {t(
            repayment
              ? '优惠只影响付款账户，不能超过还款金额。'
              : '手续费只影响账户余额：付款时额外扣除，收款时从到账金额扣除；负数表示优惠。',
          )}
        </p>
      )}
      <label>
        {t('记录时间（UTC+8）')}
        <input
          name="date"
          type="datetime-local"
          required
          max={nowMinute()}
          defaultValue={original?.date ?? nowMinute()}
        />
      </label>
      <OptionalNote initial={original?.notes} />
    </>
  );
}
