"""Checks that the features never peek at the future.

    uv run python manage.py test ml
"""

import numpy as np
import pandas as pd
from django.test import SimpleTestCase

from ml.features import FEATURE_COLUMNS, compute_features


def fake_candles(n=80, seed=0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    close = 100 * np.cumprod(1 + rng.normal(0, 0.015, n))
    high = close * (1 + rng.uniform(0, 0.02, n))
    low = close * (1 - rng.uniform(0, 0.02, n))
    return pd.DataFrame({
        'date': pd.bdate_range('2024-01-01', periods=n).date,
        'open': close * (1 + rng.normal(0, 0.005, n)),
        'high': high,
        'low': low,
        'close': close,
        'volume': rng.integers(1_000_000, 5_000_000, n).astype(float),
    })


class NoLookAheadTests(SimpleTestCase):
    def test_inputs_do_not_change_when_the_future_changes(self):
        """Wildly change every day after day t: day t's inputs must stay identical."""
        candles = fake_candles()
        t = 50
        changed = candles.copy()
        changed.loc[t + 1:, ['open', 'high', 'low', 'close']] *= 3.0
        changed.loc[t + 1:, 'volume'] *= 10

        a = compute_features(candles).set_index('date')
        b = compute_features(changed).set_index('date')
        day = candles.loc[t, 'date']
        cols = FEATURE_COLUMNS + ['usual_move', 'today_big']
        pd.testing.assert_series_equal(a.loc[day, cols], b.loc[day, cols])

    def test_only_the_target_reads_tomorrow(self):
        candles = fake_candles()
        f = compute_features(candles).set_index('date')
        t = 40
        day, nxt = candles.loc[t, 'date'], candles.loc[t + 1, 'date']
        tomorrow_move = abs(candles.loc[t + 1, 'close'] / candles.loc[t, 'close'] - 1)
        self.assertEqual(f.loc[day, 'next_date'], nxt)
        self.assertAlmostEqual(f.loc[day, 'next_move'], tomorrow_move)
        self.assertEqual(bool(f.loc[day, 'target']), tomorrow_move > f.loc[day, 'usual_move'])

    def test_last_day_has_no_target_and_warmup_is_dropped(self):
        candles = fake_candles(n=60)
        f = compute_features(candles)
        self.assertEqual(len(f), 60 - 21)
        self.assertTrue(pd.isna(f.iloc[-1]['target']))
        self.assertFalse(f[FEATURE_COLUMNS].isna().any().any())
