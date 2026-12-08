import { describe, expect, it } from 'vitest';
import { COMPANY_NAME, formatPaise } from './index';

describe('shared (P0-05 sample test)', () => {
  it('names the company', () => {
    expect(COMPANY_NAME).toBe('Lakshmi Enterprises');
  });

  it('formats paise in the Indian style', () => {
    expect(formatPaise(12345600)).toBe('₹1,23,456.00');
    expect(formatPaise(24550)).toBe('₹245.50');
    expect(formatPaise(5)).toBe('₹0.05');
  });

  it('rejects non-integer paise', () => {
    expect(() => formatPaise(1.5)).toThrow();
  });
});
