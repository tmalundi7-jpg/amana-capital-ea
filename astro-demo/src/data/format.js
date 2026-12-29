export function fmtIndex(value) {
  return Number(value).toLocaleString("en-GB", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

export function fmtPct(value) {
  const n = Number(value);
  const sign = n > 0 ? "+" : n < 0 ? "−" : "";
  return `${sign}${Math.abs(n).toFixed(2)}%`;
}

export function fmtPts(value) {
  const n = Number(value);
  const sign = n > 0 ? "+" : n < 0 ? "−" : "";
  return `${sign}${Math.abs(n).toFixed(2)}`;
}

export function ranked(stocks) {
  const gainers = [...stocks].filter((s) => s.change_pct > 0).sort((a, b) => b.change_pct - a.change_pct);
  const losers = [...stocks].filter((s) => s.change_pct < 0).sort((a, b) => a.change_pct - b.change_pct);
  return { gainers, losers };
}

export function traded(stocks) {
  return stocks
    .filter((s) => s.traded && !String(s.ticker).includes("ETF"))
    .sort((a, b) => a.ticker.localeCompare(b.ticker));
}
