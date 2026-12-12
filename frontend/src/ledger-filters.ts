import type { Position } from './api';

export type TrendRange = { from: string; to: string; grain: string; days?: number };
export function recentRange(to: string, days: number): TrendRange {
  const from = new Date(Date.parse(to + 'T00:00:00Z') - (days - 1) * 86400000);
  return { from: from.toISOString().slice(0, 10), to, grain: 'day', days };
}

export function validTrendRange({ from, to, grain }: TrendRange, today: string) {
  const maxDays = { day: 365, week: 1095, month: 3652 }[grain];
  const span = (Date.parse(to) - Date.parse(from)) / 86400000;
  return (
    maxDays !== undefined && from >= '1900-01-01' && to <= today && span >= 0 && span <= maxDays
  );
}

export type HistoryFilter = { from: string; to: string; positionId: string };
export const allHistory: HistoryFilter = { from: '', to: '', positionId: '' };

export function historyDates(end: string, days: 0 | 1 | 7 | 30) {
  if (!days) return { from: '', to: '' };
  const { from, to } = recentRange(end, days);
  return { from, to };
}

export function historyParams(filter: HistoryFilter, cursor?: string) {
  const params = new URLSearchParams({ limit: '50' });
  for (const [key, value] of Object.entries(filter)) if (value) params.set(key, value);
  if (cursor) params.set('cursor', cursor);
  return params;
}

export function matchesPosition(p: Position, search: string) {
  const query = search.trim().toLowerCase();
  return (
    !query || [p.name, p.groupName, p.currency].some((text) => text?.toLowerCase().includes(query))
  );
}
