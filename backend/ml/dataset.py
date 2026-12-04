"""Load the features table and split it by time. Shared by baselines (Day 3) and training (Day 4).

Why split by time and not at random: a random split would put, say, 14 March 2025
in training and 13 March 2025 in testing. Neighbouring days look alike, so the model
would be quizzed on days it has effectively already seen. Splitting by time asks the
honest question: trained on the past, how does it do on a future it never saw?
"""

from dataclasses import dataclass
from datetime import date, timedelta

import pandas as pd

from ml.features import FEATURE_COLUMNS
from ml.models import Feature

TEST_DAYS = 365  # the final year is the test set


def load_features() -> pd.DataFrame:
    cols = ['stock__symbol', 'date', 'next_date', *FEATURE_COLUMNS,
            'usual_move', 'today_big', 'next_move', 'target']
    df = pd.DataFrame.from_records(Feature.objects.values_list(*cols), columns=cols)
    return df.rename(columns={'stock__symbol': 'symbol'})


@dataclass
class Split:
    train: pd.DataFrame
    test: pd.DataFrame
    split_date: date


def time_split(df: pd.DataFrame, test_days: int = TEST_DAYS) -> Split:
    """Train on rows whose answer is known before split_date; test on rows from split_date on.

    A train row's answer comes from the NEXT day. Without care, the last train day
    (e.g. 20 Nov) would carry an answer from 21 Nov, which is inside the test year. So
    train rows are chosen by next_date < split_date (a one-day "embargo"); nothing the
    model learns from touches the test year.
    """
    labelled = df[df['target'].notna()].copy()
    labelled['target'] = labelled['target'].astype(bool)
    split_date = labelled['date'].max() - timedelta(days=test_days)
    train = labelled[labelled['next_date'] < split_date]
    test = labelled[labelled['date'] >= split_date]
    return Split(train=train.reset_index(drop=True), test=test.reset_index(drop=True), split_date=split_date)
