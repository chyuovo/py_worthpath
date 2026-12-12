import {
  api,
  ApiError,
  type History,
  type Overview,
  type PageResult,
  type Total,
  type User,
} from './api';
import { allOverviewCards } from './overview-cards';
import type { TrendRange } from './ledger-filters';

export function getTrend({ from, to, grain }: TrendRange) {
  return api<PageResult<Total> & { baseCurrency: string }>(
    '/trend?' + new URLSearchParams({ from, to, grain }),
  );
}

function optionalRows<T>(result: PromiseSettledResult<PageResult<T>>, user: User) {
  if (result.status === 'rejected') {
    const error = result.reason;
    if (error instanceof ApiError && [401, 403].includes(error.status)) throw error;
    return { items: [], error: error instanceof Error ? error.message : '操作失败' };
  }
  if (result.value.revealed !== !!user.revealed) return null;
  return { items: result.value.items, error: '' };
}

// Only combine snapshots with the same hidden-position visibility. A failed
// secondary request does not make the current balance disappear.
export async function getDashboard(user: User, range: TrendRange) {
  const cards = user.overviewCards ?? allOverviewCards;
  const skip = { items: [], nextCursor: null, revealed: !!user.revealed };
  const [summary, trendResult, historyResult] = await Promise.allSettled([
    api<Omit<Overview, 'trend' | 'recent'>>('/overview'),
    cards.includes('trend') || cards.includes('attribution') ? getTrend(range) : skip,
    cards.includes('recent') ? api<PageResult<History>>('/history?limit=6') : skip,
  ]);
  if (summary.status === 'rejected') throw summary.reason;
  const trend = optionalRows<Total>(trendResult, user);
  const recent = optionalRows<History>(historyResult, user);
  if (summary.value.revealed !== !!user.revealed || !trend || !recent) return null;
  if (summary.value.baseCurrency !== user.baseCurrency) return null;
  if (
    trendResult.status === 'fulfilled' &&
    'baseCurrency' in trendResult.value &&
    trendResult.value.baseCurrency !== summary.value.baseCurrency
  )
    return null;
  return {
    data: { ...summary.value, trend: trend.items, recent: recent.items },
    trendError: trend.error,
    recentError: recent.error,
  };
}
