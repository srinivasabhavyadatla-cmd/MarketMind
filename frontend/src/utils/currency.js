export const CURRENCY_META = {
  INR: { code: 'INR', symbol: '₹', locale: 'en-IN', label: 'INR (₹)' },
  USD: { code: 'USD', symbol: '$', locale: 'en-US', label: 'USD ($)' },
  EUR: { code: 'EUR', symbol: '€', locale: 'en-IE', label: 'EUR (€)' },
  GBP: { code: 'GBP', symbol: '£', locale: 'en-GB', label: 'GBP (£)' },
};

export function normalizeCurrency(currency) {
  const code = String(currency || 'INR').trim().toUpperCase();
  return CURRENCY_META[code] ? code : 'INR';
}

export function getCurrencySymbol(currency = 'INR') {
  return CURRENCY_META[normalizeCurrency(currency)].symbol;
}

/**
 * Format a numeric value in the selected display currency WITHOUT converting or multiplying values.
 */
export function formatCurrency(amount, currency = 'INR', maximumFractionDigits = 2) {
  if (amount === null || amount === undefined || amount === '') return 'N/A';
  const num = Number(amount);
  if (Number.isNaN(num)) return 'N/A';
  const meta = CURRENCY_META[normalizeCurrency(currency)];
  return `${meta.symbol}${num.toLocaleString(meta.locale, {
    minimumFractionDigits: Number.isInteger(num) ? 0 : Math.min(2, maximumFractionDigits),
    maximumFractionDigits,
  })}`;
}
