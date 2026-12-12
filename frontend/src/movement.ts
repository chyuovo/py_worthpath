import { nowMinute, requestUuid, type Position, type Transfer } from './api';
import { repaymentFee } from './repayment';

export type MovementOperation = Transfer['operation'];
export type DebtOperation = Exclude<MovementOperation, 'transfer'>;
type MovementPair = Pick<
  Transfer,
  'sourceId' | 'targetId' | 'operation' | 'sourceCurrency' | 'targetCurrency'
>;
export type MovementEdit = Pick<
  Transfer,
  'operation' | 'sourceId' | 'targetId' | 'amount' | 'received' | 'fee' | 'date' | 'notes'
>;
export type MovementInput = Readonly<MovementEdit & { requestId: string }>;

export function debtOperations(target?: Pick<Position, 'kind' | 'side'>): DebtOperation[] {
  if (target?.kind === 'account') return ['repay'];
  return target?.side === 'asset' ? ['collect', 'lend'] : ['repay', 'borrow'];
}

// Capture the time and ID once. A retry always reuses this exact object.
export function movementInput(
  fields: FormData,
  source: Pick<Position, 'id' | 'currency'>,
  target: Pick<Position, 'id' | 'currency'>,
  operation: MovementOperation,
): MovementInput {
  return Object.freeze({
    requestId: requestUuid(),
    ...movementEdit(fields, {
      sourceId: source.id,
      targetId: target.id,
      operation,
      sourceCurrency: source.currency,
      targetCurrency: target.currency,
    }),
  });
}

export function movementEdit(fields: FormData, pair: MovementPair): MovementEdit {
  const { sourceId, targetId, operation, sourceCurrency, targetCurrency } = pair;
  const amount = String(fields.get('amount') ?? '');
  return {
    operation,
    sourceId,
    targetId,
    amount,
    received: sourceCurrency === targetCurrency ? amount : String(fields.get('received') ?? ''),
    fee:
      operation === 'repay'
        ? repaymentFee(String(fields.get('discount') ?? '0'))
        : String(fields.get('fee') ?? '0'),
    notes: String(fields.get('notes') ?? ''),
    date: String(fields.get('date') ?? nowMinute()),
  };
}

export function incoming(operation: MovementOperation) {
  return operation === 'borrow' || operation === 'collect';
}

export type PendingSubmission =
  | { kind: 'movement'; input: MovementInput; quick: boolean }
  | { kind: 'balance'; positionId: string; day: string }
  | { kind: 'create'; page: string };

export const positiveAmount = String.raw`(?=.*[1-9])(0|[1-9][0-9]{0,15})([.][0-9]{1,8})?`;
export const signedAmount = String.raw`-?(0|[1-9][0-9]{0,15})([.][0-9]{1,8})?`;
