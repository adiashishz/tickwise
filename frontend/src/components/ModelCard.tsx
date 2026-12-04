import ModelBars from "@/components/ModelBars";
import type { ModelSummary, PredictionRow } from "@/lib/api";
import { fmtDate } from "@/lib/format";

const VERDICT = [
  "A bigger move than usual is unlikely",
  "Small chance of a bigger move than usual",
  "A bigger move than usual is possible",
  "A bigger move than usual is likely",
];

const pct = (x: number, digits = 0) => `${(x * 100).toFixed(digits)}%`;

function fmtInput(key: string, v: number) {
  if (key === "vol_20") return `${pct(v, 2)} a day`;
  if (key === "ret_5") return `${v > 0 ? "▲" : v < 0 ? "▼" : ""} ${pct(Math.abs(v), 2)}`.trim();
  return `${v.toFixed(2)}×`;
}

export default function ModelCard({ pred, model }: { pred: PredictionRow | null; model: ModelSummary | null }) {
  if (!pred || !model) {
    return <p className="placeholder">No model call for this stock yet.</p>;
  }

  return (
    <div className="model-card">
      <p className="verdict">
        <ModelBars level={pred.level} label={pred.label} />
        {VERDICT[pred.level]}
      </p>

      <div className="prob">
        <div className="prob-track" aria-hidden="true">
          <div className="prob-fill" style={{ width: pct(pred.probability) }} />
          <div className="prob-typical" style={{ left: pct(model.test_yes_share) }} title="A typical day" />
        </div>
        <p className="prob-text">
          <strong>{pct(pred.probability)}</strong> chance the next trading day after {fmtDate(pred.as_of)} moves
          more than {pred.usual_move != null ? `±${pct(pred.usual_move, 2)}` : "usual"}. A typical day:{" "}
          {pct(model.test_yes_share)}.
        </p>
      </div>

      <p className="no-direction">Says nothing about direction: up or down are treated the same.</p>

      <dl className="model-inputs">
        {pred.inputs.map((i) => (
          <div key={i.key}>
            <dt>{i.label}</dt>
            <dd>{fmtInput(i.key, i.value)}</dd>
          </div>
        ))}
      </dl>

      <div className="model-score">
        <p className="label">
          Test year · {fmtDate(model.test_from)} to {fmtDate(model.test_to)}
        </p>
        <table>
          <thead>
            <tr>
              <th scope="col">Model said</th>
              <th scope="col" className="num">
                Big move came
              </th>
            </tr>
          </thead>
          <tbody>
            {model.levels_on_test.map((l) => (
              <tr key={l.level}>
                <td>
                  <ModelBars level={l.level} label={l.label} /> {l.label}
                </td>
                <td className="num">{l.big_move_rate != null ? pct(l.big_move_rate) : "–"}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="vs">
          When it flags its most likely days, it&apos;s right <strong>{pct(model.precision_at_same_rate)}</strong> of the
          time vs <strong>{pct(model.dumb_precision)}</strong> for the dumb guess &ldquo;tomorrow like today&rdquo;.
          Ranking skill (AUC) {model.auc.toFixed(2)} vs {model.dumb_auc.toFixed(2)}; 0.50 is a coin flip.
        </p>
        <p className="model-meta">
          {model.kind} {model.version}, trained on data to {fmtDate(model.trained_through)}.
        </p>
      </div>
    </div>
  );
}
