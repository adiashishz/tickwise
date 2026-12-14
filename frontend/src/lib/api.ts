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

export type ModelSummary = {
  version: string;
  kind: string;
  trained_through: string;
  test_from: string;
  test_to: string;
  test_yes_share: number;
  auc: number;
  dumb_auc: number;
  precision_at_same_rate: number;
  dumb_precision: number;
  levels_on_test: { level: number; label: string; share_of_days: number; big_move_rate: number | null }[];
};

export type PredictionRow = {
  symbol: string;
  as_of: string; // the call is for the next trading day after this
  probability: number;
  level: 0 | 1 | 2 | 3;
  label: string;
  usual_move: number | null;
  inputs: { key: string; label: string; value: number }[];
};

export type PredictionsResponse = { model: ModelSummary | null; predictions: PredictionRow[] };

async function getJson<T>(url: string, signal?: AbortSignal): Promise<T> {
  const res = await fetch(url, { signal });
  if (!res.ok) throw new Error(`${url} → ${res.status}`);
  return res.json() as Promise<T>;
}

export const fetchStocks = (signal?: AbortSignal) => getJson<StockRow[]>("/api/stocks", signal);

export const fetchPredictions = (signal?: AbortSignal) =>
  getJson<PredictionsResponse>("/api/predictions", signal);

export const fetchCandles = (symbol: string, signal?: AbortSignal) =>
  getJson<CandleResponse>(`/api/candles?symbol=${encodeURIComponent(symbol)}`, signal);

// ---------- Chat (Day 5) ----------

export type ToolTable = { columns: string[]; rows: (string | number | null)[][] };

export type ToolUse = {
  summary: string; // what the lookup did, in plain English
  tool: string;
  args: Record<string, unknown>;
  ok: boolean;
  error: string | null;
  date_range: { from: string; to: string } | null;
  stocks_checked: number | null;
  table: ToolTable | null;
};

export type ChatAnswer = {
  answer: string;
  tools_used: ToolUse[];
  provider: string;
  model: string;
  stop: string;
};

export type ChatTurn = { role: "user" | "assistant"; text: string };

export async function askChat(question: string, history: ChatTurn[], signal?: AbortSignal): Promise<ChatAnswer> {
  const res = await fetch("/api/chat", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ question, history }),
    signal,
  });
  const body = await res.json().catch(() => null);
  if (!res.ok) {
    // 503: no API key for the chosen provider; 502: the provider failed; 400: bad question.
    const msg = body?.error ?? body?.question?.[0] ?? `Chat failed (${res.status})`;
    throw new Error(msg);
  }
  return body as ChatAnswer;
}
