import { test } from 'node:test';
import assert from 'node:assert/strict';
import { api, readView, ApiError, money, positionAmount, accountInputAmount } from '../src/api';
import { pendingRequests } from '../src/request-loading';
import * as navigation from '../src/navigation';

test('small API decimals stay editable and retain their sign on both sides of an account', () => {
  assert.equal(money('1e-8', 'CNY'), '¥ 0.00000001');
  assert.equal(money('-9.9e-7', 'USD'), '-US$ 0.00000099');
  assert.equal(positionAmount({ side: 'liability', amount: '1e-8' }), '-0.00000001');
  assert.equal(accountInputAmount({ kind: 'debt', side: 'asset' }, '2e-8'), '0.00000002');
  assert.equal(money('9999999999999999.99999999', 'CNY'), '¥ 9,999,999,999,999,999.99999999');
});

test('ledger changes put the sign before the currency and keep unchanged balances neutral', () => {
  assert.equal(money('1234.56', 'CNY', true), '+¥ 1,234.56');
  assert.equal(money('-1234.56', 'CNY', true), '-¥ 1,234.56');
  assert.equal(money('-0.00', 'EUR', true), '€ 0.00');
  assert.equal(money('0', '', true), '0');
  assert.equal(money('-1e-8', '', true), '-0.00000001');
});

test('hidden defaults work for sign-in, browser back and cross-page links', () => {
  assert.equal(navigation.pageForUser('admin', [], 'user'), 'overview');
  assert.equal(navigation.pageForUser('history', ['history'], 'user'), 'overview');
  assert.equal(navigation.pageForUser('account', ['account'], 'user'), 'asset');
  assert.equal(
    navigation.pageForUser(
      'overview',
      ['overview', 'history', 'account', 'asset', 'debt', 'calendar', 'schedules'],
      'readonly',
    ),
    'settings',
  );
  assert.equal(navigation.pageForUser('settings', ['settings'], 'readonly'), 'settings');
  assert.equal(navigation.pageForUser('agent-review', [], 'user'), 'agent-review');
});

test('a broken success response is never reported as a saved operation', async (t) => {
  t.mock.method(globalThis, 'fetch', async () => new Response('<html>gateway</html>'));
  await assert.rejects(api('/positions', 'POST', {}), (e: ApiError) => e.status === 502);
  assert.equal(pendingRequests(), 0);
});
test('network interruption and rejected submissions have distinct outcomes', async (t) => {
  const fetch = t.mock.method(globalThis, 'fetch', async () => {
    throw new TypeError('network');
  });
  await assert.rejects(api('/transfers', 'POST', {}), (e: ApiError) => e.status === 0);
  fetch.mock.mockImplementation(async () =>
    Response.json({ message: '余额已变化' }, { status: 409 }),
  );
  await assert.rejects(
    api('/transfers', 'POST', {}),
    (e: ApiError) => e.status === 409 && e.message === '余额已变化',
  );
  assert.equal(pendingRequests(), 0);
});

import { debtOperations, movementInput } from '../src/movement';
import { historyDates, historyParams, recentRange, validTrendRange } from '../src/ledger-filters';
import { getDashboard } from '../src/dashboard-data';
import type { User } from '../src/api';

test('quick card repayment keeps the operation, opposite fee sign, exact amount and original time', () => {
  assert.deepEqual(debtOperations({ kind: 'account', side: 'liability' }), ['repay']);
  assert.deepEqual(debtOperations({ kind: 'debt', side: 'asset' }), ['collect', 'lend']);
  const fields = new FormData();
  fields.append('discount', '0.00000001');
  fields.append('amount', '9007199254740993.12345678');
  fields.append('date', '2025-03-01T15:00');
  const value = movementInput(
    fields,
    { id: 'from', currency: 'CNY' },
    { id: 'to', currency: 'CNY' },
    'repay',
  );
  fields.set('amount', '1');
  assert.equal(value.operation, 'repay');
  assert.equal(value.amount, '9007199254740993.12345678');
  assert.equal(value.received, value.amount);
  assert.equal(value.fee, '-0.00000001');
  assert.equal(value.date, '2025-03-01T15:00');
  assert.equal(Object.isFrozen(value), true);
  assert.match(value.requestId, /^[a-f0-9-]{36}$/);
  fields.append('received', '0.001');
  fields.append('fee', '2.5');
  const crossing = movementInput(
    fields,
    { id: 'from', currency: 'CNY' },
    { id: 'to', currency: 'USD' },
    'transfer',
  );
  assert.notEqual(crossing.requestId, value.requestId);
  assert.equal(crossing.fee, '2.5');
  assert.equal(crossing.received, '0.001');
});

test('history cursors preserve the selected position and inclusive business dates', () => {
  const range = recentRange('2024-03-01', 30);
  assert.equal(range.from, '2024-02-01');
  assert.equal(validTrendRange(range, '2024-03-01'), true);
  assert.equal(validTrendRange({ ...range, to: '2024-01-31' }, '2024-03-01'), false);
  const filter = { positionId: 'a+b', from: '2024-02-29', to: '2024-03-01' };
  assert.deepEqual(Object.fromEntries(historyParams(filter, '+/=')), {
    limit: '50',
    ...filter,
    cursor: '+/=',
  });
});

test('secondary dashboard failures leave balances available while mixed visibility or currencies are discarded', async (t) => {
  const user = {
    baseCurrency: 'CNY',
    revealed: false,
    overviewCards: ['net', 'trend', 'recent'],
  } as User;
  const range = recentRange('2025-03-01', 30);
  let trend = Response.json({ message: '趋势暂不可用' }, { status: 503 });
  t.mock.method(globalThis, 'fetch', async (path: RequestInfo | URL) =>
    String(path).includes('/trend?')
      ? trend
      : Response.json({ net: '100', revealed: false, items: [], baseCurrency: 'CNY' }),
  );
  const initial = await getDashboard(user, range);
  assert.equal(initial?.data.net, '100');
  assert.equal(initial?.trendError, '趋势暂不可用');
  trend = Response.json({ items: [], revealed: true, baseCurrency: 'CNY' });
  assert.equal(await getDashboard(user, range), null);
  trend = Response.json({ items: [], revealed: false, baseCurrency: 'USD' });
  assert.equal(await getDashboard(user, range), null);
  trend = Response.json({ message: '会话已失效' }, { status: 401 });
  await assert.rejects(getDashboard(user, range), (error: ApiError) => error.status === 401);
});

import { expired } from '../src/session';
import { movementEdit } from '../src/movement';

test('a resumed tab cannot renew expired access and ignores an old lock timestamp', () => {
  const now = Date.parse('2026-03-01T10:00:00Z');
  const user = { idleMinutes: 5, revealed: true, revealUntil: new Date(now).toISOString() };
  assert.equal(expired(user, now, now), 'reveal');
  assert.equal(expired({ ...user, revealed: false }, now, now), null);
  assert.equal(expired(user, now - 300000, now), 'idle');
  assert.equal(expired({ ...user, sessionExpiresAt: user.revealUntil }, now, now), 'session');
  assert.equal(expired(user, now - 300000, now - 1), null);
});

test('movement corrections sync amounts, keep the pair and do not generate a second payment ID', () => {
  const fields = new FormData();
  for (const [name, value] of Object.entries({
    amount: '88.00000001',
    received: '22.98765432',
    date: '2026-03-01T00:30',
    discount: '2.5',
    sourceId: 'other',
    notes: 'memo',
  }))
    fields.append(name, value);
  const original = {
    sourceId: 'a',
    targetId: 'b',
    sourceCurrency: 'CNY',
    targetCurrency: 'CNY',
    operation: 'repay' as const,
  };
  const edit = movementEdit(fields, original);
  assert.deepEqual(edit, {
    sourceId: 'a',
    targetId: 'b',
    amount: '88.00000001',
    received: '88.00000001',
    date: '2026-03-01T00:30',
    operation: 'repay',
    fee: '-2.5',
    notes: 'memo',
  });
  fields.set('fee', '-0.2');
  const cross = movementEdit(fields, { ...original, operation: 'transfer', targetCurrency: 'USD' });
  assert.equal(cross.received, '22.98765432');
  assert.equal(cross.fee, '-0.2');
});

import { activeDay, monthTotals, shiftMonth } from '../src/calendar-data';

test('calendar chooses the latest active business day and does not sum incomplete valuations', () => {
  assert.equal(shiftMonth('2024-01', -1), '2023-12');
  assert.equal(shiftMonth('2024-02', 1), '2024-03');
  const days = [
    { date: '2024-02-26', income: '9999999999999999.99', expense: '12.99', complete: true },
    { date: '2024-02-27', income: '0.01', expense: '12.01', complete: true },
    { date: '2024-02-28', income: '0.00', expense: '0.00', complete: true },
  ];
  assert.equal(activeDay(days, '2024-02-29'), '2024-02-27');
  assert.equal(activeDay(days, '2024-02-26'), '2024-02-26');
  assert.deepEqual(monthTotals(days), { income: '10000000000000000.00', expense: '25.00' });
  days[2].complete = false;
  assert.equal(activeDay(days, '2024-02-29'), '2024-02-28');
  assert.equal(monthTotals(days), null);
});

test('history date presets include today without changing the selected account', () => {
  const end = '2024-03-02';
  assert.deepEqual(historyDates(end, 0), { from: '', to: '' });
  assert.deepEqual(historyDates(end, 1), { from: end, to: end });
  assert.deepEqual(historyDates(end, 7), { from: '2024-02-25', to: end });
  assert.deepEqual(historyDates(end, 30), { from: '2024-02-02', to: end });
  const query = historyParams({ positionId: 'rent', ...historyDates(end, 7) });
  assert.equal(query.get('positionId'), 'rent');
  assert.equal(query.get('from'), '2024-02-25');
});

test('view effects skip discarded mounts and never commit an old response', async (t) => {
  const commits: unknown[] = [];
  let finish!: (response: Response) => void;
  const mock = t.mock.method(
    globalThis,
    'fetch',
    () =>
      new Promise<Response>((resolve) => {
        finish = resolve;
      }),
  );
  const read = () =>
    readView(
      '/positions',
      (value) => commits.push(value),
      (error) => commits.push(error),
      () => commits.push('finished'),
    );
  read()();
  const leave = read();
  await Promise.resolve();
  assert.equal(mock.mock.calls.length, 1);
  leave();
  assert.equal(mock.mock.calls[0].arguments[1].signal.aborted, true);
  finish(Response.json({ name: 'old' }));
  await new Promise((resolve) => setTimeout(resolve, 0));
  assert.deepEqual(commits, []);
  assert.equal(pendingRequests(), 0);
  mock.mock.mockImplementation(async () => Response.json({ name: 'current' }));
  read();
  await new Promise((resolve) => setTimeout(resolve, 0));
  assert.deepEqual(commits, [{ name: 'current' }, 'finished']);
});
