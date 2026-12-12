import { ArrowRightLeft, PenLine, Settings2 } from 'lucide-react';
import { money, plainDecimal, positionAmount, type Position, type User } from './api';
import { deletionLabel } from './PositionDeletion';
import { t } from './i18n';
import { classification, excluded } from './positions';

export function PositionSummary({
  position: p,
  user,
  busy,
  onAction,
  archive,
}: {
  position: Position;
  user: User;
  busy: boolean;
  onAction: (kind: 'revision' | 'transfer' | 'debt-payment' | 'edit' | 'delete-position') => void;
  archive: () => void;
}) {
  const value = positionAmount(p);
  const canPay = !user.hiddenMenus.includes('account');
  const paymentLabel = p.side === 'liability' ? '还款' : p.kind === 'debt' ? '收款' : '收款 / 还款';
  return (
    <section className="panel detail-summary">
      <div className="detail-total">
        <div className="position-kind">
          <span>{classification(p)}</span>
          {p.hidden && <span className="badge">{t('隐藏资产')}</span>}
          {excluded(p, user) && <span className="badge">{t('不计入总览')}</span>}
        </div>
        <h2 className={value.startsWith('-') ? 'danger-text' : ''}>
          {p.valuationAvailable === false ? t('待估值') : money(value, p.currency)}
          {p.metalGrams && <small> · {plainDecimal(p.metalGrams)} g</small>}
        </h2>
        {p.currency !== user.baseCurrency && (
          <p className="muted">
            {t('折合')}{' '}
            {p.converted != null
              ? money(positionAmount(p, p.converted), user.baseCurrency)
              : t(p.valuationAvailable === false ? '待估值' : '缺少汇率')}
          </p>
        )}
        {p.notes && <p className="muted notes-display">{p.notes}</p>}
      </div>
      {user.role !== 'readonly' && (
        <div className="detail-actions">
          <div className="actions">
            {p.archived ? (
              <button className="primary" disabled={busy} onClick={archive}>
                {t('恢复项目')}
              </button>
            ) : (
              <>
                <button className="primary" disabled={busy} onClick={() => onAction('revision')}>
                  <PenLine size={16} />
                  {t(p.kind === 'asset' ? '更新估值' : '更新余额')}
                </button>
                {p.kind === 'account' && (
                  <button
                    className="secondary"
                    disabled={busy}
                    onClick={() => onAction('transfer')}
                  >
                    <ArrowRightLeft size={16} />
                    {t('转账')}
                  </button>
                )}
                {canPay && p.kind !== 'asset' && (
                  <button
                    className="secondary"
                    disabled={busy}
                    onClick={() => onAction('debt-payment')}
                  >
                    {t(paymentLabel)}
                  </button>
                )}
              </>
            )}
          </div>
          <details className="position-management">
            <summary>
              <Settings2 size={16} />
              {t('项目管理')}
            </summary>
            <p className="muted">{t('币种和资产负债属性创建后固定。归档项目仍计入总览。')}</p>
            <div className="actions">
              <button className="text" disabled={busy} onClick={() => onAction('edit')}>
                {t('编辑资料')}
              </button>
              {!p.archived && (
                <button className="text" disabled={busy} onClick={archive}>
                  {t('归档项目')}
                </button>
              )}
              <button
                className="text danger-text"
                disabled={busy}
                onClick={() => onAction('delete-position')}
              >
                {t('删除')}
                {deletionLabel(p)}
              </button>
            </div>
          </details>
        </div>
      )}
    </section>
  );
}
