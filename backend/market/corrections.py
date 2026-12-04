"""Hand-checked fixes for known errors in the downloaded price data.

The raw file in data/raw/ is never edited. load_prices applies these on load,
so every load gives the same corrected result. Each fix records why.

A split/bonus correction divides prices (and multiplies volume) by `ratio`
for every candle dated before `before`.

A history start drops every candle before that date, for stocks whose earlier
history belongs to what was effectively a different company.
"""

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class SplitFix:
    symbol: str
    before: date
    ratio: float
    reason: str


SPLIT_FIXES = [
    SplitFix(
        symbol='TRENT',
        before=date(2026, 1, 1),
        ratio=1.5,
        reason=(
            'Yahoo records a 1.5x split (1:2 bonus) on 2026-06-04 but only corrected '
            'prices from 2026-01-01 onward, leaving a fake -33% cliff on 2026-01-01 '
            '(4279.00 -> 2864.93 = 4279 / 1.5). Found by check_data on 2026-11-22.'
        ),
    ),
]


# Real trading days on which Yahoo has only a placeholder row (no trades, flat) for one
# stock while the rest of the market traded. load_prices drops placeholders, so these show
# up as gaps. We don't invent prices for them; check_data reports them as known, not new.
# Found 2026-12-04 while building Day 3 features.
KNOWN_MISSING = {
    ('JSWSTEEL', date(2022, 9, 12)),
    ('JSWSTEEL', date(2022, 10, 24)),
    ('BAJAJ-AUTO', date(2024, 1, 15)),
    ('SHRIRAMFIN', date(2024, 1, 15)),
    ('JIOFIN', date(2024, 1, 15)),
    ('ETERNAL', date(2024, 1, 15)),
    ('ETERNAL', date(2025, 4, 11)),
    ('ETERNAL', date(2025, 4, 15)),
    ('M&M', date(2025, 9, 8)),
}


@dataclass(frozen=True)
class HistoryStart:
    symbol: str
    start: date
    reason: str


HISTORY_STARTS = [
    HistoryStart(
        symbol='TMPV',
        start=date(2025, 10, 14),
        reason=(
            'Tata Motors demerged its commercial-vehicle business on 2025-10-14. '
            'Before that date the ticker was the combined company, so the -40% move '
            'that day is a demerger, not a real loss. Yahoo does not correct for '
            'demergers. Decided 2026-12-04: keep history only from the demerger, '
            'treated like a recent listing.'
        ),
    ),
]
