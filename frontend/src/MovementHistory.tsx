import { type Transfer, displayTime, money, plainDecimal } from './api';
import { type MovementEdit, movementEdit, incoming } from './movement';
import { MovementFields } from './MovementFields';
import { operationLabel } from './DebtPaymentForm';
import { t } from './i18n';

type Open = (kind: string, id: string) => void;

function MovementRoute({
  row,
  open,
  hiddenMenus = [],
}: {
  row: Transfer;
  open?: Open;
  hiddenMenus?: string[];
}) {
  function item({ kind, name }: Transfer['source'], id: string) {
    return open && !hiddenMenus.includes(kind) ? (
      <button type="button" className="text" onClick={() => open(kind, id)}>
        {name}
      </button>
    ) : (
      <span>{name}</span>
    );
  }
  return (
    <strong className="movement-route">
      {operationLabel(row.operation)} · {item(row.source, row.sourceId)}
      {incoming(row.operation) ? ' ← ' : ' → '}
      {item(row.target, row.targetId)}
    </strong>
  );
}

type Props = {
  rows: Transfer[];
  filtered?: boolean;
  busy: boolean;
  hiddenMenus: string[];
  open: Open;
  edit?: (row: Transfer) => void;
  remove?: (row: Transfer) => void;
};

export function MovementHistory({ rows, filtered, busy, hiddenMenus, open, edit, remove }: Props) {
  if (!rows.length)
    return <p className="muted">{t(filtered ? '没有符合筛选条件的记录' : '暂无资金往来记录。')}</p>;
  return (
    <div className="transfer-list">
      {rows.map((row) => {
        const fee = plainDecimal(row.fee);
        const discount = fee.startsWith('-');
        return (
          <article key={row.id}>
            <div>
              <MovementRoute row={row} open={open} hiddenMenus={hiddenMenus} />
              <small>{displayTime(row.date)}</small>
            </div>
            <p className="movement-amount">
              {money(row.amount, row.sourceCurrency)}
              {row.sourceCurrency !== row.targetCurrency && (
                <>
                  {incoming(row.operation) ? ' ← ' : ' → '}
                  {money(row.received, row.targetCurrency)}
                </>
              )}
              {!/^-?0([.]0+)?$/.test(fee) && (
                <small>
                  {t(discount ? '优惠' : '手续费')}{' '}
                  {money(discount ? fee.slice(1) : fee, row.sourceCurrency)}
                </small>
              )}
            </p>
            {row.notes && <p className="muted notes-display">{row.notes}</p>}
            {(edit || remove) && (
              <div className="actions record-actions">
                {edit && (
                  <button className="text" disabled={busy} onClick={() => edit(row)}>
                    {t('修改')}
                  </button>
                )}
                {remove && (
                  <button className="text danger-text" disabled={busy} onClick={() => remove(row)}>
                    {t('删除')}
                  </button>
                )}
              </div>
            )}
          </article>
        );
      })}
    </div>
  );
}

export function MovementEditor({
  row,
  busy,
  save,
}: {
  row: Transfer;
  busy: boolean;
  save: (id: string, data: MovementEdit) => void;
}) {
  return (
    <form
      className="transfer-form"
      onSubmit={(event) => {
        event.preventDefault();
        save(row.id, movementEdit(new FormData(event.currentTarget), row));
      }}
    >
      <div className="form-body">
        <MovementRoute row={row} />
        <MovementFields {...row} original={row} />
      </div>
      <button className="primary" disabled={busy}>
        {t(busy ? '正在保存…' : '保存')}
      </button>
    </form>
  );
}
