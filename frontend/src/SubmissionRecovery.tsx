import { t } from './i18n';
import type { PendingSubmission, MovementInput } from './movement';
import { operationLabel } from './DebtPaymentForm';
import { displayTime } from './api';

export function SubmissionRecovery({
  pending,
  busy,
  canCheck,
  retry,
  check,
}: {
  pending: PendingSubmission;
  busy: boolean;
  canCheck: boolean;
  retry: (input: MovementInput, quick: boolean) => void;
  check: () => void;
}) {
  return (
    <section className="submission-recovery">
      {pending.kind === 'movement' && (
        <strong>
          {operationLabel(pending.input.operation)} · {pending.input.amount} ·{' '}
          {displayTime(pending.input.date)}
        </strong>
      )}
      <p className="muted">
        {t(
          pending.kind === 'movement'
            ? '未收到确认。重试会使用原来的请求编号、时间和金额，避免重复记账。'
            : pending.kind === 'balance'
              ? '未收到确认。请先核对当天的记录，避免重复记账。'
              : '未收到确认。请先检查项目列表，避免重复创建。',
        )}
      </p>
      <div className="modal-actions">
        <button className="secondary" disabled={busy} onClick={check}>
          {t(
            !canCheck
              ? '返回并刷新'
              : pending.kind === 'movement'
                ? '查看资金往来'
                : pending.kind === 'balance'
                  ? '查看该项目当天的记录'
                  : '查看项目列表',
          )}
        </button>
        {pending.kind === 'movement' && (
          <button
            className="primary"
            disabled={busy}
            onClick={() => retry(pending.input, pending.quick)}
          >
            {t('重试原请求')}
          </button>
        )}
      </div>
    </section>
  );
}
