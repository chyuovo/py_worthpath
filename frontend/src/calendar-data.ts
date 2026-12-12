export type CalendarDay = { date: string; income: string; expense: string; complete: boolean };
export type CalendarEntry = {
  id: string;
  name: string;
  direction: 'income' | 'expense';
  amount: string;
  currency: string;
  converted: string | null;
  notes: string;
};
type Snapshot = { baseCurrency: string; revealed: boolean };
export type CalendarMonth = Snapshot & { month: string; items: CalendarDay[] };
export type CalendarDetail = Snapshot & { date: string; items: CalendarEntry[] };

export function shiftMonth(month: string, by: number) {
  const date = new Date(month + '-01T00:00:00Z');
  date.setUTCMonth(date.getUTCMonth() + by);
  return date.toISOString().slice(0, 7);
}

export function activeDay(days: CalendarDay[], today: string) {
  const elapsed = days.filter((d) => d.date <= today);
  return (
    [...elapsed].reverse().find((d) => !d.complete || Number(d.income) > 0 || Number(d.expense) > 0)
      ?.date ??
    elapsed.at(-1)?.date ??
    ''
  );
}

// The API publishes rounded daily base-currency amounts with two decimal
// places. Sum exactly those cells so even very large totals reconcile.
export function monthTotals(days: CalendarDay[]) {
  if (!days.length || days.some((d) => !d.complete)) return null;
  function sum(key: 'income' | 'expense') {
    let cents = 0n;
    for (const day of days) {
      const [whole, fraction = ''] = day[key].split('.');
      cents += BigInt(whole) * 100n + BigInt(fraction.padEnd(2, '0'));
    }
    return String(cents / 100n) + '.' + String(cents % 100n).padStart(2, '0');
  }
  return { income: sum('income'), expense: sum('expense') };
}
