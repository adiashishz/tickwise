"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import ChatPanel, { type ChatMessage } from "@/components/ChatPanel";
import ModelCard from "@/components/ModelCard";
import PriceChart, { type Range } from "@/components/PriceChart";
import Watchlist, { type Filter } from "@/components/Watchlist";
import {
  askChat,
  fetchCandles,
  fetchPredictions,
  fetchStocks,
  type Candle,
  type CandleResponse,
  type PredictionsResponse,
  type StockRow,
} from "@/lib/api";
import { fmtChange, fmtDate, fmtPrice, fmtVolume } from "@/lib/format";

const RANGES: Range[] = ["1M", "3M", "6M", "1Y", "5Y"];
const DEFAULT_SYMBOL = "RELIANCE";

/** Stats for the latest candle: volume vs the previous 20 days, and the usual daily move. */
function latestStats(candles: Candle[]) {
  const n = candles.length;
  if (n === 0) return null;
  const last = candles[n - 1];
  const prev20 = candles.slice(Math.max(0, n - 21), n - 1);
  const avgVol = prev20.length ? prev20.reduce((s, k) => s + k.volume, 0) / prev20.length : null;

  const moves: number[] = [];
  for (let i = Math.max(1, n - 20); i < n; i++) {
    moves.push(Math.abs(candles[i].close / candles[i - 1].close - 1) * 100);
  }
  const usualMove = moves.length ? moves.reduce((s, m) => s + m, 0) / moves.length : null;

  return {
    last,
    volRatio: avgVol ? last.volume / avgVol : null,
    usualMove,
  };
}

export default function Terminal() {
  const [stocks, setStocks] = useState<StockRow[]>([]);
  const [selected, setSelected] = useState<string | null>(null);
  const [chartData, setChartData] = useState<CandleResponse | null>(null);
  const [range, setRange] = useState<Range>("6M");
  const [filter, setFilter] = useState<Filter>("all");
  const [query, setQuery] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [preds, setPreds] = useState<PredictionsResponse | null>(null);
  const [chat, setChat] = useState<ChatMessage[]>([]);
  const [asking, setAsking] = useState(false);
  const commandRef = useRef<HTMLInputElement>(null);

  // One question at a time. Earlier turns go along as plain text so follow-ups work;
  // the model still has to call a tool again for any number (see assistant/agent.py).
  const ask = useCallback(
    (question: string) => {
      if (asking) return;
      const history = chat.filter((m) => !(m.role === "assistant" && m.error)).map((m) => ({ role: m.role, text: m.text }));
      setChat((c) => [...c, { role: "user", text: question }]);
      setAsking(true);
      askChat(question, history)
        .then((r) => setChat((c) => [...c, { role: "assistant", text: r.answer, result: r }]))
        .catch((e: Error) => setChat((c) => [...c, { role: "assistant", text: e.message, error: true }]))
        .finally(() => setAsking(false));
    },
    [asking, chat],
  );

  // Watchlist, once.
  useEffect(() => {
    const ac = new AbortController();
    fetchStocks(ac.signal)
      .then((rows) => {
        setStocks(rows);
        setSelected((cur) => cur ?? (rows.find((r) => r.symbol === DEFAULT_SYMBOL) ?? rows[0])?.symbol ?? null);
      })
      .catch((e) => {
        if (!ac.signal.aborted) setError(`Could not load the watchlist. Is the Django API running? (${e.message})`);
      });
    // Model calls are optional: the terminal still works if the model hasn't been trained yet.
    fetchPredictions(ac.signal)
      .then(setPreds)
      .catch(() => {});
    return () => ac.abort();
  }, []);

  const predBySymbol = useMemo(
    () => Object.fromEntries((preds?.predictions ?? []).map((p) => [p.symbol, p])),
    [preds],
  );

  // Candles, whenever the selected stock changes.
  useEffect(() => {
    if (!selected) return;
    const ac = new AbortController();
    fetchCandles(selected, ac.signal)
      .then((d) => {
        setChartData(d);
        setError(null);
      })
      .catch((e) => {
        if (!ac.signal.aborted) setError(`Could not load ${selected}. (${e.message})`);
      });
    return () => ac.abort();
  }, [selected]);

  // Command bar text filters the watchlist; chips filter by direction.
  const visible = useMemo(() => {
    const q = query.trim().toUpperCase();
    return stocks.filter((r) => {
      if (filter === "up" && !((r.change ?? 0) > 0)) return false;
      if (filter === "down" && !((r.change ?? 0) < 0)) return false;
      if (!q || q.startsWith("/")) return true;
      return r.symbol.includes(q) || r.name.toUpperCase().includes(q);
    });
  }, [stocks, filter, query]);

  const move = useCallback(
    (step: number) => {
      if (visible.length === 0) return;
      const i = visible.findIndex((r) => r.symbol === selected);
      const next = visible[Math.min(visible.length - 1, Math.max(0, (i < 0 ? -1 : i) + step))];
      setSelected(next.symbol);
    },
    [visible, selected],
  );

  // Keyboard first: letters jump to the command bar, "/" opens it for a question, arrows walk the list.
  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      const t = e.target as HTMLElement;
      const typing = t.tagName === "INPUT" || t.tagName === "TEXTAREA" || t.isContentEditable;
      if (typing || e.metaKey || e.ctrlKey || e.altKey) return;
      if (e.key === "/") {
        e.preventDefault();
        setQuery("/");
        commandRef.current?.focus();
      } else if (/^[a-zA-Z]$/.test(e.key)) {
        commandRef.current?.focus();
      } else if (e.key === "ArrowDown" || e.key === "ArrowUp") {
        e.preventDefault();
        move(e.key === "ArrowDown" ? 1 : -1);
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [move]);

  function onCommandKey(e: React.KeyboardEvent<HTMLInputElement>) {
    if (e.key === "Enter") {
      if (query.startsWith("/")) {
        // "/question" from the command bar goes to the chat panel.
        const question = query.slice(1).trim();
        if (question && !asking) {
          ask(question);
          setQuery("");
          commandRef.current?.blur();
        }
        return;
      }
      const q = query.trim().toUpperCase();
      if (!q) return;
      const hit = stocks.find((r) => r.symbol === q) ?? visible[0];
      if (hit) {
        setSelected(hit.symbol);
        setQuery("");
        commandRef.current?.blur();
      }
    } else if (e.key === "Escape") {
      setQuery("");
      commandRef.current?.blur();
    } else if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      move(e.key === "ArrowDown" ? 1 : -1);
    }
  }

  const row = stocks.find((r) => r.symbol === selected) ?? null;
  const loadingChart = selected != null && chartData?.symbol !== selected && !error;
  const candles = chartData?.symbol === selected ? chartData.candles : [];
  const stats = latestStats(candles);
  const change = fmtChange(row?.change ?? null, row?.change_pct ?? null);
  const asOf = stocks.reduce<string | null>((m, r) => (r.last_date && (!m || r.last_date > m) ? r.last_date : m), null);
  const typingQuestion = query.startsWith("/");

  return (
    <div className="terminal">
      <header className="topbar">
        <span className="brand">tickwise</span>
        <div className="command">
          <label htmlFor="command" className="sr-only">
            Command: type a symbol to open it, or / to ask a question
          </label>
          <span className="prompt" aria-hidden="true">&gt;</span>
          <input
            id="command"
            ref={commandRef}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={onCommandKey}
            placeholder="Type a symbol, or / to ask a question"
            autoComplete="off"
            spellCheck={false}
          />
          <kbd>/</kbd>
        </div>
        <span className="index-name">NIFTY 50</span>
        <span className="asof">{fmtDate(asOf)}</span>
      </header>
      {typingQuestion && (
        <p className="command-note" role="status">
          Type a question and press Enter to ask. The answer appears under Ask the data. Esc to cancel.
        </p>
      )}

      <main className="panels">
        <section className="panel chart-panel" aria-label="Chart">
          {error && (
            <p className="error" role="alert">
              {error}
            </p>
          )}
          <div className="chart-head">
            <div className="chart-title">
              <h1>
                {row?.symbol ?? "–"} <span className="company">{row?.name}</span>
              </h1>
              <p className="price-line">
                <span className="price">{fmtPrice(row?.last_close)}</span>
                <span className={`change dir-${change.dir}`}>{change.text}</span>
              </p>
            </div>
            <div className="ranges" role="group" aria-label="Chart range">
              {RANGES.map((r) => (
                <button key={r} type="button" className="range" aria-pressed={range === r} onClick={() => setRange(r)}>
                  {r}
                </button>
              ))}
            </div>
          </div>

          <div className="chart-wrap" aria-busy={loadingChart}>
            <PriceChart candles={candles} range={range} />
          </div>

          <dl className="stats">
            <div>
              <dt>Open</dt>
              <dd>{fmtPrice(stats?.last.open)}</dd>
            </div>
            <div>
              <dt>High</dt>
              <dd>{fmtPrice(stats?.last.high)}</dd>
            </div>
            <div>
              <dt>Low</dt>
              <dd>{fmtPrice(stats?.last.low)}</dd>
            </div>
            <div>
              <dt>Volume</dt>
              <dd>
                {fmtVolume(stats?.last.volume)}
                {stats?.volRatio != null && <span className="sub"> · {stats.volRatio.toFixed(1)}× 20-day avg</span>}
              </dd>
            </div>
            <div>
              <dt>Usual daily move</dt>
              <dd>{stats?.usualMove != null ? `±${stats.usualMove.toFixed(2)}%` : "–"}</dd>
            </div>
          </dl>
        </section>

        <Watchlist
          rows={visible}
          predictions={predBySymbol}
          selected={selected}
          onSelect={setSelected}
          filter={filter}
          onFilter={setFilter}
        />

        <aside className="panel ai-panel" aria-label="Model and assistant">
          <section className="ai-block">
            <h2 className="label">Model · Next trading day</h2>
            <ModelCard pred={selected ? (predBySymbol[selected] ?? null) : null} model={preds?.model ?? null} />
          </section>
          <section className="ai-block chat-block">
            <h2 className="label">Ask the data</h2>
            <ChatPanel messages={chat} busy={asking} onAsk={ask} />
          </section>
        </aside>
      </main>

      <footer className="statusbar">
        <span>
          Data to {fmtDate(asOf)} · {stocks.length} stocks · daily, end of day
        </span>
        <span>Paper only · no orders</span>
        <span className="keys">
          <kbd>A–Z</kbd> symbol <kbd>↑</kbd>
          <kbd>↓</kbd> list <kbd>/</kbd> ask
        </span>
        <a href="https://www.tradingview.com/" target="_blank" rel="noreferrer">
          Charts by TradingView
        </a>
      </footer>
    </div>
  );
}
