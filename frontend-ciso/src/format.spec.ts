import { describe, expect, it } from 'vitest';
import { EMPTY_VALUE, formatCount, formatScore, formatShare, orEmpty } from './format';

describe('format', () => {
  it('formats counts with Polish grouping', () => {
    expect(formatCount(5)).toBe('5');
    expect(formatCount(12345)).toMatch(/^12\s345$/);
  });

  it('formats a share of the total, or null without a total', () => {
    expect(formatShare(1, 8)).toMatch(/^12,5\s?%$/);
    expect(formatShare(2, 8)).toMatch(/^25\s?%$/);
    expect(formatShare(0, 0)).toBeNull();
  });

  it('formats ML scores to four decimals', () => {
    expect(formatScore(0.9731)).toBe('0.9731');
    expect(formatScore(0.29)).toBe('0.2900');
    expect(formatScore(null)).toBe(EMPTY_VALUE);
  });

  it('never rounds an ML score up across a threshold', () => {
    // The gateway's thresholds sit at 0.99 and 0.998: rounding would show an
    // allowed 0.99795 as blocked-looking 0.9980 and a 0.99999 as 1.0000.
    expect(formatScore(0.99795)).toBe('0.9979');
    expect(formatScore(0.99999999)).toBe('0.9999');
    expect(formatScore(0.998)).toBe('0.9980');
    expect(formatScore(1)).toBe('1.0000');
  });

  it('replaces missing text with a dash', () => {
    expect(orEmpty(null)).toBe('—');
    expect(orEmpty('rule-1')).toBe('rule-1');
  });
});
