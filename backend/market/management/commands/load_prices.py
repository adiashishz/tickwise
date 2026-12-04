"""Load a saved price file from data/raw/ into the candles table.

Safe to re-run: existing (stock, date) rows are updated, never duplicated.

    uv run python manage.py load_prices ../data/raw/prices_2026-11-22.parquet
"""

from decimal import Decimal
from pathlib import Path

import pandas as pd
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from market.corrections import HISTORY_STARTS, SPLIT_FIXES
from market.models import Candle, Stock

PRICE_COLS = ['Open', 'High', 'Low', 'Close']


def to_decimal(x: float) -> Decimal:
    return Decimal(str(round(float(x), 4)))


class Command(BaseCommand):
    help = 'Load a saved parquet price file into the candles table.'

    def add_arguments(self, parser):
        parser.add_argument('path', type=Path)

    def handle(self, *args, path: Path, **options):
        if not path.exists():
            raise CommandError(f'{path} not found')

        wide = pd.read_parquet(path)
        stocks = {s.yahoo_ticker: s for s in Stock.objects.all()}

        total = 0
        skipped = []
        with transaction.atomic():
            for ticker, stock in sorted(stocks.items()):
                if ticker not in wide.columns.get_level_values(0):
                    skipped.append(stock.symbol)
                    continue

                df = wide[ticker][PRICE_COLS + ['Volume']]
                # Days before a stock listed (or that Yahoo has no row for) are all-NaN.
                df = df.dropna(subset=PRICE_COLS)
                if df.empty:
                    skipped.append(stock.symbol)
                    continue

                for fix in (f for f in SPLIT_FIXES if f.symbol == stock.symbol):
                    mask = df.index.date < fix.before
                    df = df.astype(float)
                    df.loc[mask, PRICE_COLS] = df.loc[mask, PRICE_COLS] / fix.ratio
                    df.loc[mask, 'Volume'] = df.loc[mask, 'Volume'] * fix.ratio
                    self.stdout.write(
                        f'  Fix {fix.symbol}: {int(mask.sum())} candles before {fix.before} / {fix.ratio}'
                    )

                for cut in (c for c in HISTORY_STARTS if c.symbol == stock.symbol):
                    df = df[df.index.date >= cut.start]
                    # Remove rows from any earlier load that predate the cut.
                    removed, _ = Candle.objects.filter(stock=stock, date__lt=cut.start).delete()
                    self.stdout.write(
                        f'  Cut {cut.symbol}: history from {cut.start} ({removed} old rows removed)'
                    )

                candles = [
                    Candle(
                        stock=stock,
                        date=idx.date(),
                        open=to_decimal(row.Open),
                        high=to_decimal(row.High),
                        low=to_decimal(row.Low),
                        close=to_decimal(row.Close),
                        volume=int(row.Volume) if pd.notna(row.Volume) else 0,
                    )
                    for idx, row in df.iterrows()
                ]
                Candle.objects.bulk_create(
                    candles,
                    update_conflicts=True,
                    unique_fields=['stock', 'date'],
                    update_fields=['open', 'high', 'low', 'close', 'volume'],
                    batch_size=2000,
                )
                first = Candle.objects.filter(stock=stock).order_by('date').values_list('date', flat=True).first()
                stock.history_start = first
                stock.save(update_fields=['history_start'])
                total += len(candles)

        self.stdout.write(self.style.SUCCESS(
            f'Loaded {total} candles for {len(stocks) - len(skipped)} stocks. '
            f'Table now has {Candle.objects.count()} rows.'
        ))
        if skipped:
            self.stdout.write(self.style.WARNING(f'No data in file for: {", ".join(skipped)}'))
