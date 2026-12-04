"""The scores reported for every model and dumb guess (PLAN.md section 7)."""

from sklearn.metrics import accuracy_score, precision_score, recall_score, roc_auc_score


def score(y_true, y_pred, y_prob=None) -> dict:
    """
    accuracy:  out of all days, how often the call was right
    precision: when it said "yes, big move", how often that was right
    recall:    out of the real big-move days, how many it caught
    yes_rate:  how often it said "yes" (a model that never says yes has recall 0)
    auc:       ranking skill, ignoring the yes/no cut-off. Pick one real big-move day and
               one calm day at random: how often did the model give the big day the higher
               score? 0.5 = no skill (coin flip), 1.0 = perfect. Needs y_prob (a score per
               day); for a plain yes/no guess, pass the guess itself.
    """
    out = {
        'accuracy': round(float(accuracy_score(y_true, y_pred)), 4),
        'precision': round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        'recall': round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        'yes_rate': round(float(sum(bool(p) for p in y_pred) / len(y_pred)), 4),
    }
    if y_prob is not None:
        out['auc'] = round(float(roc_auc_score(y_true, y_prob)), 4)
    return out


def format_table(rows: dict[str, dict]) -> str:
    """Plain-text table: one row per model."""
    head = f'{"":<28}{"accuracy":>10}{"precision":>11}{"recall":>9}{"yes rate":>10}{"AUC":>8}'
    lines = [head, '-' * len(head)]
    for name, s in rows.items():
        auc = f'{s["auc"]:.3f}' if 'auc' in s else '–'
        lines.append(f'{name:<28}{s["accuracy"]:>10.1%}{s["precision"]:>11.1%}'
                     f'{s["recall"]:>9.1%}{s["yes_rate"]:>10.1%}{auc:>8}')
    return '\n'.join(lines)
