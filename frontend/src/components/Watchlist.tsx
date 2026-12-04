"use client";

import { useEffect, useRef } from "react";

import ModelBars from "@/components/ModelBars";
import type { PredictionRow, StockRow } from "@/lib/api";
import { fmtPct, fmtPrice } from "@/lib/format";

export type Filter = "all" | "up" | "down";

const FILTERS: { id: Filter; label: string }[] = [
  { id: "all", label: "All" },
  { id: "up", label: "▲ Up" },
  { id: "down", label: "▼ Down" },
];

export default function Watchlist({
  rows,
  predictions,
  selected,
  onSelect,
  filter,
  onFilter,
}: {
  rows: StockRow[];
  predictions: Record<string, PredictionRow>;
  selected: string | null;
  onSelect: (symbol: string) => void;
  filter: Filter;
  onFilter: (f: Filter) => void;
}) {
  const selectedRef = useRef<HTMLButtonElement>(null);

  // Keep the selected row in view when it changes from the keyboard.
  useEffect(() => {
    selectedRef.current?.scrollIntoView({ block: "nearest" });
  }, [selected]);

  return (
    <section className="panel watchlist" aria-label="Watchlist">
      <div className="panel-head">
        <h2 className="label">Watchlist</h2>
        <div className="chips" role="group" aria-label="Filter watchlist">
          {FILTERS.map((f) => (
            <button
              key={f.id}
              type="button"
              className="chip"
              aria-pressed={filter === f.id}
              onClick={() => onFilter(f.id)}
            >
              {f.label}
            </button>
          ))}
        </div>
      </div>

      <div className="wl-cols label" aria-hidden="true">
        <span>Symbol</span>
        <span className="num">Last</span>
        <span className="num">Day</span>
        <span className="num">Model</span>
      </div>

      <ul className="wl-list">
        {rows.map((r) => {
          const ch = fmtPct(r.change_pct);
          const isSel = r.symbol === selected;
          return (
            <li key={r.symbol}>
              <button
                type="button"
                ref={isSel ? selectedRef : undefined}
                className="wl-row"
                aria-current={isSel ? "true" : undefined}
                title={`${r.name} · ${r.sector}`}
                onClick={() => onSelect(r.symbol)}
              >
                <span className="wl-sym">{r.symbol}</span>
                <span className="num">{fmtPrice(r.last_close)}</span>
                <span className={`num dir-${ch.dir}`}>{ch.text}</span>
                <span className="num">
                  <ModelBars level={predictions[r.symbol]?.level ?? null} label={predictions[r.symbol]?.label} />
                </span>
              </button>
            </li>
          );
        })}
        {rows.length === 0 && <li className="wl-empty">No stocks match.</li>}
      </ul>

      <p className="wl-legend">
        <ModelBars level={3} label="Likely" /> Model: chance of a bigger-than-usual move on the next trading day.
        More bars, more likely. Not direction.
      </p>
    </section>
  );
}
