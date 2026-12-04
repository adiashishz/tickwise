/** Three rising bars: how many are filled = the model's level (0 quiet … 3 likely). */
export default function ModelBars({ level, label }: { level: number | null; label?: string }) {
  if (level == null) return <span className="model-bars-empty">–</span>;
  return (
    <span className="model-bars" role="img" aria-label={`Model: ${label ?? `level ${level} of 3`}`}>
      {[6, 10, 14].map((h, i) => (
        <span key={h} className={i < level ? "bar on" : "bar"} style={{ height: h }} />
      ))}
    </span>
  );
}
