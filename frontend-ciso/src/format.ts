export const EMPTY_VALUE = '—';

const countFormatter = new Intl.NumberFormat('pl-PL');
const shareFormatter = new Intl.NumberFormat('pl-PL', {
  style: 'percent',
  maximumFractionDigits: 1,
});

export function formatCount(value: number): string {
  return countFormatter.format(value);
}

/** `part` as a percentage of `total`; null when there is nothing to divide by. */
export function formatShare(part: number, total: number): string | null {
  return total > 0 ? shareFormatter.format(part / total) : null;
}

const SCORE_DECIMALS = 4;
const SCORE_SCALE = 10 ** SCORE_DECIMALS;

/**
 * An ML score truncated, never rounded, to four decimals.
 *
 * The gateway's review/block thresholds sit near 1 (0.99, 0.998), so rounding
 * could show an allowed score as one at or past a threshold. The epsilon only
 * absorbs float error (0.29 * 10^4 is 2899.9999...), not real score digits.
 */
export function formatScore(value: number | null): string {
  if (value === null) return EMPTY_VALUE;
  return (Math.floor(value * SCORE_SCALE + 1e-9) / SCORE_SCALE).toFixed(SCORE_DECIMALS);
}

export function orEmpty(value: string | null): string {
  return value ?? EMPTY_VALUE;
}
