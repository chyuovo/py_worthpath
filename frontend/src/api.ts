import { beginRequest } from './request-loading';
export class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
  ) {
    super(message);
  }
}
export async function api<T>(
  path: string,
  method = 'GET',
  data?: unknown,
  controller = new AbortController(),
): Promise<T> {
  const finish = path === '/auth/activity' ? () => {} : beginRequest(method !== 'GET');
  const timer = setTimeout(() => controller.abort(), method === 'GET' ? 20000 : 60000);
  try {
    const res = await fetch('/api' + path, {
      method,
      signal: controller.signal,
      credentials: 'same-origin',
      headers: data === undefined ? {} : { 'Content-Type': 'application/json' },
      body: data === undefined ? undefined : JSON.stringify(data),
    });
    const body = await res.json().catch(() => null);
    if (!res.ok) throw new ApiError(body?.message || '服务响应异常', res.status);
    if (!body || typeof body !== 'object') throw new ApiError('服务响应异常', 502);
    return body;
  } catch (error) {
    if (error instanceof ApiError) throw error;
    throw new ApiError('网络连接失败或超时，请检查网络', 0);
  } finally {
    clearTimeout(timer);
    finish();
  }
}

// For reads tied to one mounted view. Strict Mode may immediately clean up
// and recreate an effect. Avoid issuing its first request or applying stale data.
export function readView<T>(
  path: string,
  receive: (value: T) => void,
  reject: (error: ApiError) => void,
  settled?: () => void,
) {
  const request = new AbortController();
  queueMicrotask(async () => {
    if (request.signal.aborted) return;
    try {
      const value = await api<T>(path, 'GET', undefined, request);
      if (!request.signal.aborted) receive(value);
    } catch (error) {
      if (!request.signal.aborted)
        reject(error instanceof ApiError ? error : new ApiError('服务响应异常', 502));
    } finally {
      if (!request.signal.aborted) settled?.();
    }
  });
  return () => request.abort();
}

export function uncertainResult(error: unknown) {
  return error instanceof ApiError && (error.status === 0 || error.status >= 500);
}
export type User = {
  id?: string;
  role?: 'admin' | 'user' | 'readonly';
  mustChangePassword?: boolean;
  username: string;
  baseCurrency: string;
  hiddenMenus: string[];
  showNotes: boolean;
  idleMinutes: number;
  accountGroupOrder?: string[];
  sessionHours?: number;
  requireHiddenPassword?: boolean;
  overviewCards?: string[];
  includeIndependentAssets?: boolean;
  sessionExpiresAt?: string;
  revealed?: boolean;
  revealUntil?: string | null;
  lastActivity?: string;
};
export type History = {
  id: string;
  sequence: number;
  createdAt: string | null;
  time: string;
  positionId: string;
  name: string;
  kind: string;
  side: string;
  before: string;
  after: string;
  delta: string;
  currency: string;
  date: string;
  notes: string;
  reason: string;
};
export type Position = {
  lastRepaymentMonth?: string | null;
  activityDate?: string | null;
  updatedAt?: string;
  included?: boolean;
  metalType?: string | null;
  metalCostPerGram?: string | null;
  metalCost?: string | null;
  metalProfit?: string | null;
  valuationAvailable?: boolean;
  metalGrams?: string | null;
  metalPurity?: string;
  autoValuation?: boolean;
  groupName?: string;
  iconId?: string | null;
  id: string;
  kind: string;
  side: string;
  name: string;
  category: string;
  currency: string;
  amount: string;
  notes: string;
  archived: boolean;
  hidden: boolean;
  converted: string | null;
  rateDate: string | null;
  outgoing: { targetId: string; target: { name: string; kind: string } }[];
};
export type Total = {
  date: string;
  assets: string;
  liabilities: string;
  net: string;
  complete: boolean;
  missing: string[];
  missingValuations?: { id: string; name: string }[];
  balanceChange?: string | null;
  fxChange?: string | null;
};
export type Overview = Total & {
  baseCurrency: string;
  revealed: boolean;
  trend: Total[];
  recent: History[];
  items: {
    id: string;
    included: boolean;
    kind: string;
    converted: string | null;
    rateDate: string | null;
    currency: string;
    amount: string;
    source: string | null;
  }[];
};
export type Rate = {
  currency: string;
  baseCurrency: string;
  rate: string;
  date: string;
  source: string;
};
export const currencies = ['CNY', 'USD', 'HKD', 'EUR', 'GBP', 'JPY', 'AUD', 'CAD', 'CHF', 'SGD'];
export function today() {
  return new Intl.DateTimeFormat('en-CA', {
    timeZone: 'Asia/Hong_Kong',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).format(new Date());
}
export const nowMinute = () => new Date(Date.now() + 8 * 3600000).toISOString().slice(0, 16);
export const displayTime = (s: string) => s.replace('T', ' ');
// The API also returns Decimal.js notation for very small balances. Never
// round-trip a monetary value through a JavaScript floating point number.
export function plainDecimal(value: string) {
  const match = /^(-?)(\d)(?:\.(\d+))?e-(\d{1,2})$/i.exec(value);
  if (!match || Number(match[4]) < 1) return value;
  return match[1] + '0.' + '0'.repeat(Number(match[4]) - 1) + match[2] + (match[3] || '');
}
export function money(v: string, currency: string, signed = false) {
  const amount = plainDecimal(v);
  const sign = /^-?0(\.0+)?$/.test(amount) ? '' : amount.startsWith('-') ? '-' : signed ? '+' : '';
  const [whole, frac] = amount.replace(/^-/, '').split('.');
  const symbol =
    (
      { CNY: '¥', USD: 'US$', HKD: 'HK$', EUR: '€', GBP: '£', JPY: 'JP¥' } as Record<string, string>
    )[currency] || currency;
  return (
    sign +
    (symbol ? symbol + ' ' : '') +
    `${whole.replace(/\B(?=(\d{3})+(?!\d))/g, ',')}${frac !== undefined ? '.' + frac : ''}`
  );
}

export type Transfer = {
  id: string;
  operation: 'transfer' | 'borrow' | 'lend' | 'collect' | 'repay';
  sourceId: string;
  targetId: string;
  source: { name: string; kind: string };
  target: { name: string; kind: string };
  sourceCurrency: string;
  targetCurrency: string;
  amount: string;
  received: string;
  fee: string;
  date: string;
  notes: string;
};

// getRandomValues also works when a development tunnel uses plain HTTP.
export function requestUuid() {
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  bytes[6] = (bytes[6] & 15) | 64;
  bytes[8] = (bytes[8] & 63) | 128;
  const hex = Array.from(bytes, (v) => v.toString(16).padStart(2, '0')).join('');
  return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
}

export type PageResult<T> = { items: T[]; nextCursor: string | null; revealed: boolean };

// Stored liability balances are amounts owed; negative account balances are credit.
export function positionAmount(
  p: Pick<Position, 'side'> & { amount?: string },
  value = p.amount || '0',
) {
  value = plainDecimal(value);
  if (p.side !== 'liability' || /^-?0(?:\.0+)?$/.test(value))
    return value.replace(/^-0(?=\.0+$|$)/, '0');
  return value.startsWith('-') ? value.slice(1) : '-' + value;
}
export function accountInputAmount(p: Pick<Position, 'kind' | 'side'>, value: string) {
  return p.kind === 'account' ? positionAmount(p, value) : plainDecimal(value);
}

export const iconUrl = (id: string) => '/api/icons/' + encodeURIComponent(id) + '/image';
