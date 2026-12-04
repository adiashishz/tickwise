"""Day 1 "done when" check: rows, start date, gaps, duplicates per stock.

    uv run python manage.py check_data
    uv run python manage.py check_data --jump 0.25   # flag one-day moves over 25%

A "trading day" is any date on which at least 80% of loaded stocks have a candle.
A "gap" is a trading day, between a stock's first candle and the last trading day,
on which that stock has no candle. Gaps listed in market/corrections.KNOWN_MISSING
(Yahoo has no trades for that stock-day) are reported as "known", not as failures.
"""

from django.core.management.base import BaseCommand
from django.db import connection

from market.corrections import KNOWN_MISSING

GAP_LIST_SQL = """
WITH loaded AS (SELECT COUNT(DISTINCT stock_id) AS n FROM candles),
trading_days AS (
    SELECT date FROM candles GROUP BY date
    HAVING COUNT(*) >= 0.8 * (SELECT n FROM loaded)
),
per_stock AS (SELECT stock_id, MIN(date) AS first FROM candles GROUP BY stock_id)
SELECT s.symbol, t.date
FROM per_stock p
JOIN stocks s ON s.id = p.stock_id
JOIN trading_days t ON t.date >= p.first AND t.date <= (SELECT MAX(date) FROM trading_days)
LEFT JOIN candles c ON c.stock_id = p.stock_id AND c.date = t.date
WHERE c.id IS NULL
ORDER BY s.symbol, t.date
"""

SUMMARY_SQL = """
WITH loaded AS (
    SELECT COUNT(DISTINCT stock_id) AS n FROM candles
),
trading_days AS (
    SELECT date FROM candles
    GROUP BY date
    HAVING COUNT(*) >= 0.8 * (SELECT n FROM loaded)
),
bounds AS (
    SELECT MAX(date) AS last_day FROM trading_days
),
per_stock AS (
    SELECT stock_id, COUNT(*) AS rows, MIN(date) AS first, MAX(date) AS last
    FROM candles GROUP BY stock_id
),
gaps AS (
    SELECT p.stock_id, COUNT(*) AS gaps
    FROM per_stock p
    JOIN trading_days t ON t.date BETWEEN p.first AND (SELECT last_day FROM bounds)
    LEFT JOIN candles c ON c.stock_id = p.stock_id AND c.date = t.date
    WHERE c.id IS NULL
    GROUP BY p.stock_id
),
dupes AS (
    SELECT stock_id, SUM(cnt - 1) AS dupes
    FROM (SELECT stock_id, date, COUNT(*) AS cnt FROM candles GROUP BY stock_id, date) x
    WHERE cnt > 1 GROUP BY stock_id
)
SELECT s.symbol, COALESCE(p.rows, 0), p.first, p.last,
       COALESCE(g.gaps, 0), COALESCE(d.dupes, 0)
FROM stocks s
LEFT JOIN per_stock p ON p.stock_id = s.id
LEFT JOIN gaps g ON g.stock_id = s.id
LEFT JOIN dupes d ON d.stock_id = s.id
ORDER BY s.symbol
"""

JUMPS_SQL = """
SELECT symbol, date, prev_close, close, close / prev_close - 1 AS change
FROM (
    SELECT s.symbol, c.date, c.close,
           LAG(c.close) OVER (PARTITION BY c.stock_id ORDER BY c.date) AS prev_close
    FROM candles c JOIN stocks s ON s.id = c.stock_id
) x
WHERE prev_close IS NOT NULL AND ABS(close / prev_close - 1) > %s
ORDER BY symbol, date
"""


class Command(BaseCommand):
    help = 'Per-stock row count, start date, gaps, and duplicates; flags suspicious one-day jumps.'

    def add_arguments(self, parser):
        parser.add_argument('--jump', type=float, default=0.25,
                            help='flag one-day close-to-close moves bigger than this (default 0.25)')

    def handle(self, *args, jump: float, **options):
        with connection.cursor() as cur:
            cur.execute(SUMMARY_SQL)
            rows = cur.fetchall()
            cur.execute(JUMPS_SQL, [jump])
            jumps = cur.fetchall()
            cur.execute(GAP_LIST_SQL)
            gap_list = cur.fetchall()

        known = {}
        new_gaps = []
        for symbol, d in gap_list:
            if (symbol, d) in KNOWN_MISSING:
                known[symbol] = known.get(symbol, 0) + 1
            else:
                new_gaps.append((symbol, d))

        header = (f'{"symbol":<12}{"rows":>6}  {"start":<11} {"last":<11}'
                  f'{"gaps":>6}{"known":>7}{"dupes":>7}')
        self.stdout.write(header)
        self.stdout.write('-' * len(header))
        for symbol, n, first, last, gaps, dupes in rows:
            k = known.get(symbol, 0)
            line = (f'{symbol:<12}{n:>6}  {first or "-"!s:<11} {last or "-"!s:<11}'
                    f'{gaps - k:>6}{k:>7}{dupes:>7}')
            bad = n == 0 or gaps - k or dupes
            self.stdout.write(self.style.WARNING(line) if bad else line)

        total_rows = sum(r[1] for r in rows)
        total_gaps = len(new_gaps)
        total_known = sum(known.values())
        total_dupes = sum(r[5] for r in rows)
        empty = [r[0] for r in rows if r[1] == 0]
        self.stdout.write('-' * len(header))
        self.stdout.write(f'{len(rows)} stocks, {total_rows} candles, {total_gaps} gaps, '
                          f'{total_known} known missing days, {total_dupes} duplicates')
        if empty:
            self.stdout.write(self.style.WARNING(f'No candles: {", ".join(empty)}'))
        for symbol, d in new_gaps[:30]:
            self.stdout.write(self.style.WARNING(f'  gap: {symbol} {d}'))

        self.stdout.write(f'\nOne-day moves over {jump:.0%} (possible uncorrected splits):')
        if not jumps:
            self.stdout.write('  none')
        for symbol, d, prev, close, change in jumps:
            self.stdout.write(f'  {symbol:<12} {d}  {prev:>10.2f} -> {close:>10.2f}  ({change:+.1%})')

        ok = not empty and total_gaps == 0 and total_dupes == 0
        self.stdout.write(self.style.SUCCESS('\nPASS') if ok else self.style.ERROR('\nNOT CLEAN YET'))
