const price = new Intl.NumberFormat("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const compact = new Intl.NumberFormat("en-IN", { notation: "compact", maximumFractionDigits: 1 });
const longDate = new Intl.DateTimeFormat("en-IN", { day: "numeric", month: "short", year: "numeric" });

export const fmtPrice = (n: number | null | undefined) => (n == null ? "–" : price.format(n));
export const fmtVolume = (n: number | null | undefined) => (n == null ? "–" : compact.format(n));
export const fmtDate = (iso: string | null | undefined) =>
  iso ? longDate.format(new Date(`${iso}T00:00:00`)) : "–";

/** Arrow plus signed number. Up and down are never shown by colour alone. */
export function fmtChange(change: number | null, pct: number | null) {
  if (change == null || pct == null) return { text: "–", dir: "flat" as const };
  const dir = change > 0 ? ("up" as const) : change < 0 ? ("down" as const) : ("flat" as const);
  const arrow = dir === "up" ? "▲" : dir === "down" ? "▼" : "";
  return {
    text: `${arrow} ${price.format(Math.abs(change))} (${Math.abs(pct).toFixed(2)}%)`.trim(),
    dir,
  };
}

export function fmtPct(pct: number | null) {
  if (pct == null) return { text: "–", dir: "flat" as const };
  const dir = pct > 0 ? ("up" as const) : pct < 0 ? ("down" as const) : ("flat" as const);
  const arrow = dir === "up" ? "▲" : dir === "down" ? "▼" : "";
  return { text: `${arrow} ${Math.abs(pct).toFixed(2)}%`.trim(), dir };
}
