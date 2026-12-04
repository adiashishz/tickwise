"""Train both models, choose one on validation data, score everything on the test year,
and save the chosen model.

    uv run python manage.py train_model

Order matters, and it is the whole point of honest testing:
  1. Training period only: fit each model on its first part, compare them on the last
     6 months (validation). The better one is chosen HERE, before the test year is touched.
  2. Refit both on the full training period, then score them once on the test year,
     next to the dumb guesses. Both are reported, whatever the numbers are.

Writes ml/results/model_results.json (scores only) and ml/artifacts/model_v1.joblib
(the fitted model; git-ignored, rebuild with this command).
"""

import json
from pathlib import Path

import joblib
import numpy as np
from django.core.management.base import BaseCommand

from ml.dataset import load_features, time_split
from ml.evaluate import format_table, score
from ml.features import FEATURE_COLUMNS
from ml.train import (
    LEVEL_LABELS, MODELS, THRESHOLD, input_weights, level_cutoffs, precision_at_rate,
    probabilities, to_level, validation_split,
)

ML_DIR = Path(__file__).resolve().parents[2]
RESULTS = ML_DIR / 'results' / 'model_results.json'
ARTIFACT = ML_DIR / 'artifacts' / 'model_v1.joblib'
MODEL_VERSION = 'v1'


class Command(BaseCommand):
    help = 'Train logistic regression and random forest, choose on validation, score on the test year.'

    def handle(self, *args, **options):
        split = time_split(load_features())
        train, test = split.train, split.test
        y_test = test['target']

        # ---- 1. Choose a model using the training period only ----
        val = validation_split(train)
        val_auc = {}
        for key, (_, make) in MODELS.items():
            m = make().fit(val.train[FEATURE_COLUMNS], val.train['target'])
            val_auc[key] = score(val.test['target'], probabilities(m, val.test) >= THRESHOLD,
                                 probabilities(m, val.test))['auc']
        chosen = max(val_auc, key=val_auc.get)
        self.stdout.write(
            f'Validation ({val.split_date} on, {len(val.test)} rows) AUC: '
            + ', '.join(f'{MODELS[k][0]} {v:.3f}' for k, v in val_auc.items())
            + f'  ->  chosen: {MODELS[chosen][0]}\n'
        )

        # ---- 2. Refit on the full training period; score once on the test year ----
        persistence = test['today_big'].astype(bool)
        persistence_rate = float(persistence.mean())
        rows = {
            'Always "no"': score(y_test, [False] * len(test), [0] * len(test)),
            'Tomorrow like today': score(y_test, persistence, persistence),
        }
        rows['Tomorrow like today']['precision_at_same_rate'] = rows['Tomorrow like today']['precision']

        fitted, test_prob, train_prob = {}, {}, {}
        for key, (label, make) in MODELS.items():
            m = make().fit(train[FEATURE_COLUMNS], train['target'])
            fitted[key] = m
            test_prob[key] = probabilities(m, test)
            train_prob[key] = probabilities(m, train)
            s = score(y_test, test_prob[key] >= THRESHOLD, test_prob[key])
            s['precision_at_same_rate'] = precision_at_rate(y_test, test_prob[key], persistence_rate)
            rows[label] = s

        self.stdout.write(f'Test year: {len(test)} rows, {test["date"].min()} to {test["date"].max()}, '
                          f'{y_test.mean():.1%} "yes"\n')
        self.stdout.write(format_table(rows))
        self.stdout.write(
            f'\nPrecision when each says "yes" on the same {persistence_rate:.1%} of days '
            '(its most likely ones):'
        )
        for name, s in rows.items():
            if 'precision_at_same_rate' in s:
                self.stdout.write(f'  {name:<26}{s["precision_at_same_rate"]:.1%}')

        # ---- Levels (watchlist bars): cut-offs from TRAINING scores; checked on the test year ----
        cutoffs = level_cutoffs(train_prob[chosen])
        levels = np.array([to_level(p, cutoffs) for p in test_prob[chosen]])
        level_check = []
        for lv, name in enumerate(LEVEL_LABELS):
            mask = levels == lv
            level_check.append({
                'level': lv, 'label': name,
                'share_of_days': round(float(mask.mean()), 4),
                'big_move_rate': round(float(y_test[mask].mean()), 4) if mask.any() else None,
            })
        self.stdout.write(f'\nLevels for {MODELS[chosen][0]} on the test year (cut-offs {cutoffs}):')
        for r in level_check:
            rate = f'{r["big_move_rate"]:.1%}' if r['big_move_rate'] is not None else '–'
            self.stdout.write(f'  {r["level"]} {r["label"]:<13} {r["share_of_days"]:>6.1%} of days, '
                              f'big move on {rate}')

        # ---- Save ----
        ARTIFACT.parent.mkdir(exist_ok=True)
        joblib.dump({
            'model': fitted[chosen], 'kind': chosen, 'version': MODEL_VERSION,
            'inputs': FEATURE_COLUMNS, 'threshold': THRESHOLD, 'level_cutoffs': cutoffs,
            'trained_through': train['date'].max().isoformat(),
        }, ARTIFACT)

        RESULTS.write_text(json.dumps({
            'version': MODEL_VERSION,
            'chosen': chosen,
            'chosen_label': MODELS[chosen][0],
            'validation': {'from': val.split_date.isoformat(), 'rows': len(val.test), 'auc': val_auc},
            'train': {'rows': len(train), 'from': train['date'].min().isoformat(),
                      'to': train['date'].max().isoformat()},
            'test': {'rows': len(test), 'from': test['date'].min().isoformat(),
                     'to': test['date'].max().isoformat(), 'yes_share': round(float(y_test.mean()), 4)},
            'threshold': THRESHOLD,
            'scores': rows,
            'level_cutoffs': cutoffs,
            'levels_on_test': level_check,
            'input_weights': {k: input_weights(k, m) for k, m in fitted.items()},
        }, indent=2) + '\n')
        self.stdout.write(self.style.SUCCESS(f'\nSaved model to {ARTIFACT.name} and scores to {RESULTS.name}'))

