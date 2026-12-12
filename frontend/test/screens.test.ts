import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createElement, type ComponentProps } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { AuthScreen } from '../src/AuthScreen';
import { Dashboard } from '../src/Dashboard';
import { HistoryTable } from '../src/HistoryTable';
import { SubmissionRecovery } from '../src/SubmissionRecovery';
import type { History, Overview, User } from '../src/api';
import type { PendingSubmission } from '../src/movement';

const noop = () => {};
const date = '2026-01-31';
const card: History = {
  id: 'rev1',
  sequence: 1,
  date,
  time: date + 'T16:00',
  createdAt: null,
  positionId: 'card',
  name: '信用卡',
  currency: 'CNY',
  kind: 'account',
  side: 'liability',
  before: '350',
  after: '230',
  delta: '-120',
  notes: '本月还款',
  reason: 'loan_repay',
};
const user: User = {
  username: '示例',
  role: 'user',
  hiddenMenus: [],
  showNotes: true,
  idleMinutes: 10,
  baseCurrency: 'CNY',
};
const overview: Overview = {
  date,
  baseCurrency: 'CNY',
  assets: '0',
  liabilities: '230',
  net: '-230',
  revealed: false,
  complete: true,
  missing: [],
  trend: [],
  recent: [card],
  items: [
    {
      id: 'card',
      included: true,
      kind: 'account',
      currency: 'CNY',
      amount: '230',
      converted: '230',
      rateDate: null,
      source: null,
    },
  ],
};

function dashboard(
  changes: Partial<User>,
  data: Overview = overview,
  props: Partial<ComponentProps<typeof Dashboard>> = {},
) {
  return renderToStaticMarkup(
    createElement(Dashboard, {
      data,
      user: { ...user, ...changes },
      range: { from: '2026-01-01', to: date, grain: 'day' },
      setRange: noop,
      open: noop,
      create: noop,
      settings: noop,
      trendError: '',
      retryTrend: noop,
      recentError: '',
      retryRecent: noop,
      ...props,
    }),
  );
}

test('empty ledgers only offer visible, permitted creation paths', () => {
  const empty = { ...overview, items: [], recent: [], net: '0', liabilities: '0' };
  const choices = dashboard({ hiddenMenus: ['asset', 'debt'] }, empty);
  assert.match(choices, /新增账户/);
  assert.doesNotMatch(choices, /新增独立资产|新增债务/);
  const readOnly = dashboard({ role: 'readonly' }, empty);
  assert.match(readOnly, /暂无可见项目/);
  assert.doesNotMatch(readOnly, /新增账户|新增独立资产|新增债务/);
});

test('a trend failure leaves balances and recent changes available without hidden navigation links', () => {
  const html = dashboard({ hiddenMenus: ['history', 'account'] }, overview, {
    trendError: '趋势暂不可用',
  });
  assert.match(html, /趋势暂不可用/);
  assert.match(html, /重试/);
  assert.match(html, /-¥ 230/);
  assert.match(html, /\+¥ 120/);
  assert.match(html, /信用卡/);
  assert.doesNotMatch(html, /查看全部|<button class="recent-row"/);
});

test('masked overview does not render amounts, sign styling, chart or account names', () => {
  const storage = Object.getOwnPropertyDescriptor(globalThis, 'localStorage');
  try {
    Object.defineProperty(globalThis, 'localStorage', {
      configurable: true,
      value: { getItem: (key: string) => (key === 'worthpath.mask' ? 'on' : null) },
    });
    const html = dashboard({});
    assert.match(html, /显示总览金额/);
    assert.doesNotMatch(html, /¥|danger-text|信用卡|最近变化|净资产轨迹/);
  } finally {
    if (storage) Object.defineProperty(globalThis, 'localStorage', storage);
    else Reflect.deleteProperty(globalThis, 'localStorage');
  }
});

test('history distinguishes an empty filter and directs paired corrections to the movement', () => {
  const rows = [card];
  const render = (props: ComponentProps<typeof HistoryTable>) =>
    renderToStaticMarkup(createElement(HistoryTable, props));
  assert.match(render({ rows: [], filtered: true }), /没有符合筛选条件的记录/);
  const readOnly = render({ rows });
  assert.match(readOnly, /查看明细/);
  assert.match(readOnly, /\+¥ 120/);
  assert.doesNotMatch(readOnly, /修改资金往来|更正|删除/);
  assert.match(render({ rows, correct: noop }), /修改资金往来/);
});

test('an unconfirmed write offers replay only when the original request has an idempotency key', () => {
  const render = (pending: PendingSubmission) =>
    renderToStaticMarkup(
      createElement(SubmissionRecovery, {
        pending,
        busy: false,
        canCheck: true,
        retry: noop,
        check: noop,
      }),
    );
  const balance = render({ kind: 'balance', positionId: 'card', day: date });
  assert.match(balance, /查看该项目当天的记录/);
  assert.doesNotMatch(balance, /重试原请求/);
  const creation = render({ kind: 'create', page: 'account' });
  assert.match(creation, /查看项目列表/);
  assert.doesNotMatch(creation, /重试原请求/);
  const transfer = render({
    kind: 'movement',
    quick: true,
    input: {
      operation: 'repay',
      requestId: 'original',
      sourceId: 'bank',
      targetId: 'card',
      amount: '120',
      received: '120',
      fee: '0',
      date: card.time,
      notes: '',
    },
  });
  assert.match(transfer, /重试原请求/);
  assert.match(transfer, /查看资金往来/);
});

test('registration requires confirmation and login keeps browser credential autofill', () => {
  const render = (registering: boolean) =>
    renderToStaticMarkup(
      createElement(AuthScreen, {
        registering,
        remember: false,
        error: '',
        busy: false,
        submit: noop,
        toggleMode: noop,
        setRemember: noop,
      }),
    );
  assert.match(render(false), /autocomplete="current-password"/i);
  assert.doesNotMatch(render(false), /name="confirmation"/);
  assert.match(render(true), /name="confirmation"/);
  assert.equal(render(true).match(/autocomplete="new-password"/gi)?.length, 2);
});
