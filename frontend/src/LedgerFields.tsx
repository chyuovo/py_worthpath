import { useId, useRef, useState } from 'react';
import { t } from './i18n';
import { signedAmount } from './movement';
import { repaymentFee } from './repayment';

export function OptionalNote({ initial }: { initial?: string | null }) {
  return (
    <details className="optional-note note-field" open={!!initial}>
      <summary>{t(initial ? '备注' : '添加备注')}</summary>
      <textarea
        aria-label={t('备注')}
        name="notes"
        maxLength={2000}
        rows={2}
        defaultValue={initial ?? ''}
      />
    </details>
  );
}

// Decimal phone keyboards often omit the minus key. Keep the raw decimal string
// so changing the sign never rounds an amount or discards trailing zeros.
export function FeeField({
  repayment,
  currency,
  fee = '0',
  busy,
}: {
  repayment: boolean;
  currency: string;
  fee?: string;
  busy?: boolean;
}) {
  const id = useId();
  const input = useRef<HTMLInputElement>(null);
  const [value, setValue] = useState(() => (repayment ? repaymentFee(fee) : fee));
  function flip() {
    setValue(value.startsWith('-') ? value.slice(1) : value === '0' ? '-' : '-' + value);
    input.current?.focus();
  }
  return (
    <div className="fee-field">
      <label htmlFor={id}>
        {t(repayment ? '还款优惠（负数表示手续费）' : '手续费（优惠填负数）')} ({currency})
      </label>
      <div>
        <input
          id={id}
          ref={input}
          name={repayment ? 'discount' : 'fee'}
          inputMode="decimal"
          pattern={signedAmount}
          value={value}
          required
          disabled={busy}
          onFocus={(event) => {
            if (value === '0') event.target.select();
          }}
          onChange={(event) => setValue(event.target.value)}
        />
        <button
          className="secondary"
          type="button"
          aria-label={t('切换正负号')}
          title={t('切换正负号')}
          disabled={busy}
          onClick={flip}
        >
          ±
        </button>
      </div>
    </div>
  );
}
