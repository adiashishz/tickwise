export type StockRow = {
  symbol: string;
  name: string;
  sector: string;
  history_start: string | null;
  last_date: string | null;
  last_close: number | null;
  change: number | null;
  change_pct: number | null;
};

export type Candle = {
  time: string; // YYYY-MM-DD
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
};

export type CandleResponse = {
  symbol: string;
  name: string;
  sector: string;
  candles: Candle[];
};

async function getJson<T>(url: string, signal?: AbortSignal): Promise<T> {
  const res = await fetch(url, { signal });
  if (!res.ok) throw new Error(`${url} → ${res.status}`);
  return res.json() as Promise<T>;
}

export const fetchStocks = (signal?: AbortSignal) => getJson<StockRow[]>("/api/stocks", signal);

export const fetchCandles = (symbol: string, signal?: AbortSignal) =>
  getJson<CandleResponse>(`/api/candles?symbol=${encodeURIComponent(symbol)}`, signal);
