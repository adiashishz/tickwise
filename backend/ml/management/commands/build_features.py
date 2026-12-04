"""Compute model inputs and targets for every stock and store them in the features table.

    uv run python manage.py build_features

Rebuilds from scratch each run (per stock, inside one transaction), so it is safe to repeat.
"""

import pandas as pd
from django.core.management.base import BaseCommand
from django.db import transaction

from market.models import Candle, Stock
from ml.features import FEATURE_COLUMNS, compute_features
from ml.models import Feature


def _none_if_nan(x):
    return None if pd.isna(x) else x


class Command(BaseCommand):
    help = 'Build the features table (model inputs + yes/no target) from candles.'

    def handle(self, *args, **options):
        total = labelled = yes = 0
        with transaction.atomic():
            Feature.objects.all().delete()
            for stock in Stock.objects.order_by('symbol'):
                rows = Candle.objects.filter(stock=stock).values_list(
                    'date', 'open', 'high', 'low', 'close', 'volume')
                candles = pd.DataFrame.from_records(
                    rows, columns=['date', 'open', 'high', 'low', 'close', 'volume'])
                if len(candles) < 30:
                    self.stdout.write(self.style.WARNING(f'  {stock.symbol}: only {len(candles)} candles, skipped'))
                    continue
                candles[['open', 'high', 'low', 'close', 'volume']] = (
                    candles[['open', 'high', 'low', 'close', 'volume']].astype(float))

                f = compute_features(candles)
                objs = [
                    Feature(
                        stock=stock,
                        date=row.date,
                        **{c: float(getattr(row, c)) for c in FEATURE_COLUMNS if c != 'day_of_week'},
                        day_of_week=int(row.day_of_week),
                        usual_move=float(row.usual_move),
                        today_big=bool(row.today_big),
                        next_date=_none_if_nan(row.next_date),
                        next_move=_none_if_nan(row.next_move),
                        target=None if pd.isna(row.target) else bool(row.target),
                    )
                    for row in f.itertuples(index=False)
                ]
                Feature.objects.bulk_create(objs, batch_size=2000)

                t = f['target'].dropna()
                total += len(f)
                labelled += len(t)
                yes += int(t.sum())

        self.stdout.write(self.style.SUCCESS(
            f'{total} feature rows for {Stock.objects.count()} stocks; '
            f'{labelled} with an answer, of which {yes} ({yes / labelled:.1%}) are "bigger than usual" days.'
        ))
