"""Turn daily candles into model inputs ("features") and the yes/no answer ("target").

The question (PLAN.md section 7):
    Will tomorrow's move, up or down, be bigger than this stock's usual daily move?

One rule matters more than any other here: every input for day t may use only
what was known at day t's close. The target is the only column allowed to look
at day t+1. Each line below says which days it reads.

Notation: r_t = close_t / close_{t-1} - 1, the day's return (e.g. 0.012 = +1.2%).
"""

import numpy as np
import pandas as pd

# The model's inputs. Day 4 trains on exactly these columns.
FEATURE_COLUMNS = [
    'ret_1',         # r_t: today's return
    'ret_5',         # return over the last 5 trading days
    'ret_20',        # return over the last 20 trading days
    'vol_5',         # how jumpy: std of r over the last 5 days (t-4..t)
    'vol_20',        # how jumpy: std of r over the last 20 days (t-19..t)
    'volume_ratio',  # today's volume / average volume of the previous 20 days
    'range_ratio',   # today's (high-low)/close / its average over the previous 20 days
    'day_of_week',   # 0 = Monday ... 4 = Friday
]

WINDOW = 20  # "usual" means the last 20 trading days, about one month


def compute_features(candles: pd.DataFrame) -> pd.DataFrame:
    """Features and target for ONE stock.

    `candles` has columns date, open, high, low, close, volume (floats), one row per
    trading day. Returns one row per usable day. Days without 21 days of history are
    dropped; the last day keeps its features but has no target (tomorrow is unknown).
    """
    df = candles.sort_values('date').reset_index(drop=True)
    close = df['close']

    r = close.pct_change()                       # reads t-1, t
    abs_r = r.abs()

    out = pd.DataFrame({'date': df['date']})
    out['ret_1'] = r
    out['ret_5'] = close / close.shift(5) - 1    # reads t-5, t
    out['ret_20'] = close / close.shift(WINDOW) - 1
    out['vol_5'] = r.rolling(5).std()            # reads t-4..t
    out['vol_20'] = r.rolling(WINDOW).std()      # reads t-19..t

    # Compare today with the PREVIOUS 20 days (shift(1)), so today isn't part of its own "normal".
    out['volume_ratio'] = df['volume'] / df['volume'].shift(1).rolling(WINDOW).mean()
    day_range = (df['high'] - df['low']) / close
    out['range_ratio'] = day_range / day_range.shift(1).rolling(WINDOW).mean()

    out['day_of_week'] = pd.to_datetime(df['date']).dt.dayofweek

    # "Usual daily move" as of today's close: average size of the last 20 returns (t-19..t).
    # Same definition as the "Usual daily move" stat on the terminal screen.
    usual = abs_r.rolling(WINDOW).mean()
    out['usual_move'] = usual

    # For dumb guess 2 ("tomorrow will be like today"): was TODAY bigger than usual,
    # judged against the 20 days before today? This mirrors how the target judges tomorrow.
    out['today_big'] = abs_r > usual.shift(1)

    # ---- Target: the only place that looks at tomorrow (t+1) ----
    next_abs = abs_r.shift(-1)
    out['next_date'] = df['date'].shift(-1)
    out['next_move'] = next_abs
    out['target'] = (next_abs > usual).where(next_abs.notna())  # NaN on the last day

    # Volume of 0 in the average would give inf; treat as missing.
    out = out.replace([np.inf, -np.inf], np.nan)

    # Drop the warm-up days: anything missing an input, or missing the yardstick for today_big.
    needed = FEATURE_COLUMNS + ['usual_move']
    out = out[out[needed].notna().all(axis=1) & usual.shift(1).notna()]
    return out.reset_index(drop=True)
