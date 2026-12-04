"use client";

import {
  CandlestickSeries,
  ColorType,
  HistogramSeries,
  createChart,
  type IChartApi,
  type ISeriesApi,
  type Time,
} from "lightweight-charts";
import { useEffect, useRef } from "react";

import type { Candle } from "@/lib/api";

// DESIGN.md tokens. The chart draws on canvas, so it needs raw values, not CSS vars.
const C = {
  panel: "#FFFFFF",
  soft: "#EEF1F4",
  hairline: "#D9DEE5",
  muted: "#5B6676",
  up: "#0B7A75",
  down: "#C2410C",
  upVol: "rgba(11, 122, 117, 0.38)",
  downVol: "rgba(194, 65, 12, 0.38)",
};

export type Range = "1M" | "3M" | "6M" | "1Y" | "5Y";
const MONTHS: Record<Range, number> = { "1M": 1, "3M": 3, "6M": 6, "1Y": 12, "5Y": 60 };

function rangeStart(lastIso: string, months: number): string {
  const d = new Date(`${lastIso}T00:00:00Z`);
  d.setUTCMonth(d.getUTCMonth() - months);
  return d.toISOString().slice(0, 10);
}

export default function PriceChart({ candles, range }: { candles: Candle[]; range: Range }) {
  const box = useRef<HTMLDivElement>(null);
  const chart = useRef<IChartApi | null>(null);
  const priceSeries = useRef<ISeriesApi<"Candlestick"> | null>(null);
  const volumeSeries = useRef<ISeriesApi<"Histogram"> | null>(null);

  // Create the chart once.
  useEffect(() => {
    if (!box.current) return;
    const c = createChart(box.current, {
      autoSize: true,
      layout: {
        background: { type: ColorType.Solid, color: C.panel },
        textColor: C.muted,
        fontFamily: "var(--font-inter), Inter, system-ui, sans-serif",
        fontSize: 11,
        attributionLogo: true, // licence requirement: keep the TradingView credit visible
        panes: { separatorColor: C.hairline, enableResize: false },
      },
      grid: { vertLines: { color: C.soft }, horzLines: { color: C.soft } },
      rightPriceScale: { borderColor: C.hairline },
      timeScale: { borderColor: C.hairline, rightOffset: 4 },
      crosshair: { mode: 1 },
    });

    priceSeries.current = c.addSeries(CandlestickSeries, {
      upColor: C.up,
      downColor: C.down,
      borderUpColor: C.up,
      borderDownColor: C.down,
      wickUpColor: C.up,
      wickDownColor: C.down,
      priceLineVisible: false,
    });

    // Volume sits in its own pane beneath the candles.
    volumeSeries.current = c.addSeries(
      HistogramSeries,
      { priceFormat: { type: "volume" }, priceLineVisible: false, lastValueVisible: false },
      1,
    );
    c.panes()[0].setStretchFactor(3);
    c.panes()[1].setStretchFactor(1);

    chart.current = c;
    return () => {
      c.remove();
      chart.current = null;
    };
  }, []);

  // New data: redraw both series.
  useEffect(() => {
    if (!priceSeries.current || !volumeSeries.current) return;
    priceSeries.current.setData(
      candles.map((k) => ({ time: k.time as Time, open: k.open, high: k.high, low: k.low, close: k.close })),
    );
    volumeSeries.current.setData(
      candles.map((k) => ({
        time: k.time as Time,
        value: k.volume,
        color: k.close >= k.open ? C.upVol : C.downVol,
      })),
    );
  }, [candles]);

  // Range buttons: show the last N months.
  useEffect(() => {
    if (!chart.current || candles.length === 0) return;
    const last = candles[candles.length - 1].time;
    const first = candles[0].time;
    const from = rangeStart(last, MONTHS[range]);
    chart.current.timeScale().setVisibleRange({
      from: (from < first ? first : from) as Time,
      to: last as Time,
    });
  }, [candles, range]);

  return <div ref={box} className="chart-canvas" role="img" aria-label="Candlestick chart with volume" />;
}
