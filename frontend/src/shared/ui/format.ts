const numbers = new Intl.NumberFormat('en-US', { maximumFractionDigits: 2 });
export const num = (v: number | null | undefined) => v == null ? '—' : numbers.format(v);
export const pct = (v: number | null | undefined) => v == null ? '—' : v.toFixed(1) + '%';
export const money = (v: number | null | undefined) => v == null ? '—' : '$' + (v / 1_000_000).toFixed(2) + 'M';
export const time = (v: string | null | undefined) => v == null ? '—' : v.slice(11, 19);

/** A cleared condition can recover or cease to apply; never display these as the same outcome. */
export const clearReasonLabel = (value: import('../contracts/monitoring').AlertClearReason | null | undefined) =>
  value === 'Recovered' ? 'Recovered' : value === 'NoLongerApplicable' ? 'No longer applicable' : '—';
