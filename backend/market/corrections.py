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
