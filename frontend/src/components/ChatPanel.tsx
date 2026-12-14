"use client";

import { useEffect, useRef, useState } from "react";

import type { ChatAnswer, ToolTable, ToolUse } from "@/lib/api";
import { fmtDate, fmtPrice } from "@/lib/format";

export type ChatMessage =
  | { role: "user"; text: string }
  | { role: "assistant"; text: string; result?: ChatAnswer; error?: boolean };

type Props = {
  messages: ChatMessage[];
  busy: boolean;
  onAsk: (question: string) => void;
};

/** "Ask the data": question bubbles, answers, and under each answer the exact tool calls behind it. */
export default function ChatPanel({ messages, busy, onAsk }: Props) {
  const [draft, setDraft] = useState("");
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ block: "nearest" });
  }, [messages, busy]);

  function submit(e: React.FormEvent) {
    e.preventDefault();
    const q = draft.trim();
    if (!q || busy) return;
    onAsk(q);
    setDraft("");
  }

  return (
    <div className="chat">
      <div className="chat-log" aria-live="polite">
        {messages.length === 0 && (
          <p className="chat-hint">Try: “Which IT stocks fell more than 3% this week?”</p>
        )}
        {messages.map((m, i) =>
          m.role === "user" ? (
            <p key={i} className="bubble-q">
              {m.text}
            </p>
          ) : (
            <div key={i} className="answer">
              <p className={m.error ? "answer-text error-text" : "answer-text"}>{m.text}</p>
              {m.result?.tools_used.map((t, j) => <ToolTrace key={j} use={t} />)}
              {m.result && (
                <p className="answer-meta">
                  {m.result.provider} · {m.result.model}
                </p>
              )}
            </div>
          ),
        )}
        {busy && (
          <p className="working" role="status">
            Working…
          </p>
        )}
        <div ref={endRef} />
      </div>

      <form className="ask" onSubmit={submit}>
        <label htmlFor="ask-input" className="sr-only">
          Ask a question about the Nifty 50 data
        </label>
        <input
          id="ask-input"
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          placeholder="Ask about prices, moves, volume…"
          maxLength={500}
          autoComplete="off"
        />
        <button type="submit" disabled={busy || !draft.trim()}>
          Ask
        </button>
      </form>
      <p className="footnote">Answers come only from this project&apos;s data. No buy or sell advice.</p>
    </div>
  );
}

function fmtArgs(args: Record<string, unknown>) {
  return Object.entries(args)
    .filter(([, v]) => v !== null && v !== undefined)
    .map(([k, v]) => `${k}: ${JSON.stringify(v)}`)
    .join(", ");
}

function ToolTrace({ use }: { use: ToolUse }) {
  // Plain English first; the exact function call stays one click away, so the answer can be checked.
  const facts = use.ok
    ? [
        use.date_range && `${fmtDate(use.date_range.from)} → ${fmtDate(use.date_range.to)}`,
        use.stocks_checked != null && `${use.stocks_checked} stock${use.stocks_checked === 1 ? "" : "s"} checked`,
      ].filter(Boolean)
    : [];
  return (
    <div className="trace">
      <p className="trace-summary">{use.summary}</p>
      {facts.length > 0 && <p className="trace-facts">{facts.join(" · ")}</p>}
      {use.table && <ResultTable table={use.table} />}
      <details className="trace-call">
        <summary>Show call</summary>
        <code>
          {use.tool}({fmtArgs(use.args)})
        </code>
      </details>
    </div>
  );
}

function cell(col: string, v: string | number | null) {
  if (v === null) return <>–</>;
  if (typeof v !== "number") return <>{v}</>;
  if (col.includes("%")) {
    // Never colour alone: an arrow as well (DESIGN.md principle 3).
    const dir = v > 0 ? "up" : v < 0 ? "down" : "flat";
    const arrow = v > 0 ? "▲ " : v < 0 ? "▼ " : "";
    return <span className={`dir-${dir}`}>{arrow}{Math.abs(v).toFixed(2)}%</span>;
  }
  if (col === "Volume") return <>{v.toLocaleString("en-IN")}</>;
  if (col === "Vol ratio") return <>{v.toFixed(2)}×</>;
  return <>{fmtPrice(v)}</>; // prices: always two decimals
}

function ResultTable({ table }: { table: ToolTable }) {
  return (
    <table className="result-table">
      <thead>
        <tr>
          {table.columns.map((c) => (
            <th key={c} scope="col">
              {c}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {table.rows.map((r, i) => (
          <tr key={i}>
            {r.map((v, j) => (
              <td key={j}>{cell(table.columns[j], v)}</td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  );
}
