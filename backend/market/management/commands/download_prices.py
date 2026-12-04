"""Download daily prices for every stock in one batched call and save them to data/raw/.

Rule from PLAN.md section 5: download once, keep it. This command refuses to
overwrite a file it already wrote today, and it never touches the database;
load_prices reads the saved file.

    uv run python manage.py download_prices            # 5 years, all stocks
    uv run python manage.py download_prices --force    # overwrite today's file
"""

from datetime import date

import pandas as pd
import yfinance as yf
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from market.models import Stock


class Command(BaseCommand):
    help = 'One batched yfinance download of daily prices, saved to data/raw/ as parquet.'

    def add_arguments(self, parser):
        parser.add_argument('--period', default='5y', help='yfinance period (default 5y)')
        parser.add_argument('--force', action='store_true', help="overwrite today's file")

    def handle(self, *args, period: str, force: bool, **options):
        stocks = list(Stock.objects.order_by('symbol'))
        if not stocks:
            raise CommandError('stocks table is empty; run load_stocks first')

        out_dir = settings.DATA_DIR / 'raw'
        out_dir.mkdir(parents=True, exist_ok=True)
        out_path = out_dir / f'prices_{date.today().isoformat()}.parquet'
        if out_path.exists() and not force:
            raise CommandError(
                f'{out_path} already exists. Load it with load_prices, '
                'or pass --force if you really mean to download again.'
            )

        tickers = [s.yahoo_ticker for s in stocks]
        self.stdout.write(f'Downloading {len(tickers)} tickers, period={period}, in one batch...')

        # auto_adjust=False: Open/High/Low/Close/Volume are corrected for splits and
        # bonuses but NOT for dividends; "Adj Close" (dividend-adjusted) comes too.
        df = yf.download(
            tickers,
            period=period,
            interval='1d',
            auto_adjust=False,
            actions=False,
            group_by='ticker',
            threads=True,
            progress=False,
        )
        if df is None or df.empty:
            raise CommandError('Download returned nothing. Yahoo may be blocking; see PLAN.md fallbacks.')

        # One column level per ticker; keep only what we expect.
        got = [t for t in tickers if t in df.columns.get_level_values(0)]
        empty = [t for t in tickers if t not in got or df[t]['Close'].dropna().empty]

        df.columns = pd.MultiIndex.from_tuples([(str(a), str(b)) for a, b in df.columns])
        df.attrs = {}
        df.to_parquet(out_path)

        self.stdout.write(self.style.SUCCESS(
            f'Saved {out_path} ({df.shape[0]} days x {len(got)} tickers, '
            f'{df.index.min().date()} to {df.index.max().date()})'
        ))
        if empty:
            self.stdout.write(self.style.WARNING(f'No data for: {", ".join(empty)}'))
        if len(empty) > len(tickers) // 2:
            self.stdout.write(self.style.ERROR(
                'Most tickers came back empty. Stop here and switch to fallback 1 (jugaad-data).'
            ))
