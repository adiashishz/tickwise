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

        total = dropped_placeholders = removed_stale = 0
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

                # Yahoo placeholder rows: no trades at all (volume 0) and open = high = low = close.
                # They appear on non-trading days (e.g. all 50 stocks on 2026-01-15) and would look
                # like perfectly calm days to the model. Days that are flat but DID trade (a stock
                # locked at its price limit) have volume and are kept.
                placeholder = (
                    (df['Volume'].fillna(0) == 0)
                    & (df['Open'] == df['High']) & (df['High'] == df['Low']) & (df['Low'] == df['Close'])
                )
                if placeholder.any():
                    df = df[~placeholder]
                    dropped_placeholders += int(placeholder.sum())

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
                    self.stdout.write(f'  Cut {cut.symbol}: history from {cut.start}')

                # The table mirrors the cleaned file: remove rows from earlier loads that are no
                # longer in it (placeholders, days before a history cut).
                keep = set(df.index.date)
                stale = Candle.objects.filter(stock=stock).exclude(date__in=keep)
                removed_stale += stale.delete()[0]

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
        self.stdout.write(f'Dropped {dropped_placeholders} Yahoo placeholder rows (no trades, flat); '
                          f'removed {removed_stale} stale rows from earlier loads.')
        if skipped:
            self.stdout.write(self.style.WARNING(f'No data in file for: {", ".join(skipped)}'))
