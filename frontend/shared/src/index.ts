// Shared code for the staff app and website: API client (A0), labelled rule preview (B4),
// formatting. Kept tiny in P0.

export const COMPANY_NAME = 'Lakshmi Enterprises';

/** Format integer paise as Indian rupees, e.g. 12345600 -> "₹1,23,456.00". */
export function formatPaise(paise: number): string {
  if (!Number.isSafeInteger(paise)) throw new Error('paise must be an integer');
  const sign = paise < 0 ? '-' : '';
  const abs = Math.abs(paise);
  const rupees = Math.trunc(abs / 100);
  const rest = String(abs % 100).padStart(2, '0');
  return `${sign}₹${rupees.toLocaleString('en-IN')}.${rest}`;
}

export * from './api/client';
