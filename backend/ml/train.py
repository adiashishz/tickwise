"""The two models from PLAN.md section 7, and how one is chosen.

1. Logistic regression: adds up the inputs, each multiplied by a learned weight, and
   turns the total into a probability. Simple, fast, and its weights can be read.
2. Random forest: hundreds of small yes/no decision trees ("is vol_5 above 2%? is
   volume_ratio above 1.5?"), each trained on a random slice of the data; the forest's
   probability is the share of trees that vote yes. Catches combinations and curves that
   a weighted sum can't, at the cost of being harder to read.
"""

from datetime import timedelta

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, StandardScaler

from ml.dataset import Split, split_at
from ml.features import FEATURE_COLUMNS

VALIDATION_DAYS = 182  # last ~6 months of the training period, used only to pick a model
THRESHOLD = 0.5        # probability at or above this = a "yes" call

# Ratios like volume_ratio are lopsided (mostly near 1, sometimes 60). Logistic regression
# reads every input on a straight line, so one 60x day would swamp it; log1p squashes the tail.
LOG_INPUTS = ['volume_ratio', 'range_ratio']
PLAIN_INPUTS = [c for c in FEATURE_COLUMNS if c not in LOG_INPUTS + ['day_of_week']]


def make_logistic() -> Pipeline:
    prep = ColumnTransformer([
        ('log', Pipeline([('log1p', FunctionTransformer(np.log1p, feature_names_out='one-to-one')), ('scale', StandardScaler())]), LOG_INPUTS),
        # Put every input on the same scale (mean 0, spread 1) so the weights are comparable.
        ('plain', StandardScaler(), PLAIN_INPUTS),
        # Monday isn't "less than" Friday: give each weekday its own yes/no column.
        ('day', OneHotEncoder(handle_unknown='ignore'), ['day_of_week']),
    ])
    return Pipeline([('prep', prep), ('model', LogisticRegression(max_iter=2000))])


def make_forest() -> RandomForestClassifier:
    # Trees don't care about scale or lopsided inputs, so no preparation is needed.
    # min_samples_leaf=100: every final leaf must cover 100+ training days. That stops trees
    # from memorising one-off days (overfitting) in data this noisy.
    return RandomForestClassifier(
        n_estimators=300, min_samples_leaf=100, max_features='sqrt', n_jobs=-1, random_state=42,
    )


MODELS = {
    'logistic_regression': ('Logistic regression', make_logistic),
    'random_forest': ('Random forest', make_forest),
}


def probabilities(model, X: pd.DataFrame) -> np.ndarray:
    return model.predict_proba(X[FEATURE_COLUMNS])[:, 1]


def validation_split(train: pd.DataFrame) -> Split:
    """Carve the last ~6 months off the training period, with the same one-day gap."""
    return split_at(train, train['date'].max() - timedelta(days=VALIDATION_DAYS))


def precision_at_rate(y_true: pd.Series, prob: np.ndarray, yes_rate: float) -> float:
    """If the model may say "yes" on only this share of days (its most likely ones), how
    often is it right? Lets us compare it with a dumb guess at the same number of yes calls."""
    k = max(1, int(round(yes_rate * len(prob))))
    top = np.argsort(-prob)[:k]
    return round(float(np.asarray(y_true)[top].mean()), 4)


def level_cutoffs(train_prob: np.ndarray) -> list[float]:
    """The watchlist's 0-3 bars, from where a probability falls among TRAINING-period scores.

    0 quiet        bottom 40% of days
    1 small chance 40th to 70th percentile
    2 possible     70th to 90th
    3 likely       top 10%
    """
    return [round(float(q), 4) for q in np.quantile(train_prob, [0.4, 0.7, 0.9])]


def to_level(prob: float, cutoffs: list[float]) -> int:
    return int(sum(prob >= c for c in cutoffs))


LEVEL_LABELS = ['Quiet', 'Small chance', 'Possible', 'Likely']


def input_weights(name: str, model) -> dict[str, float]:
    """How much each input matters, for the lesson notes and the model card."""
    if name == 'random_forest':
        return {c: round(float(w), 4) for c, w in zip(FEATURE_COLUMNS, model.feature_importances_)}
    names = model.named_steps['prep'].get_feature_names_out()
    coefs = model.named_steps['model'].coef_[0]
    return {n.split('__', 1)[1]: round(float(w), 4) for n, w in zip(names, coefs)}
