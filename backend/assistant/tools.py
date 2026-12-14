"""The functions ("tools") the chat model may call. They are the ONLY source of numbers
in an answer: the model picks a tool and its arguments, we run a plain database query,
and the model writes its answer from what comes back.

Each tool returns a dict with:
    date_range      the trading days the numbers cover (the model must quote it)
    stocks_checked  how many stocks the query looked at
    ...             the tool's own results
and a small `display` table for the chat panel, so the UI needs no per-tool code.

Bad arguments raise ToolError; the agent sends the message back to the model, which can
retry or tell the person.
"""

from dataclasses import dataclass
from datetime import date
from typing import Callable

from django.db.models import Max, Q

from assistant.llm.base import ToolSpec
from market.models import Candle, Stock
from ml.models import Feature

MAX_HISTORY_DAYS = 250  # about a year of trading days per call; keeps the model's input small
MAX_PERIOD_DAYS = 250


class ToolError(Exception):
    """A problem with the model's arguments, explained in words it can act on."""


# ---------- helpers ----------

def sectors() -> list[str]:
    return sorted(Stock.objects.values_list('sector', flat=True).distinct())


# Everyday words for sectors -> the official NSE industry names stored in the DB.
SECTOR_ALIASES = {
    'it': 'Information Technology', 'tech': 'Information Technology', 'software': 'Information Technology',
    'bank': 'Financial Services', 'banks': 'Financial Services', 'banking': 'Financial Services',
    'finance': 'Financial Services', 'financials': 'Financial Services',
    'fmcg': 'Fast Moving Consumer Goods', 'consumer goods': 'Fast Moving Consumer Goods',
    'auto': 'Automobile and Auto Components', 'autos': 'Automobile and Auto Components',
    'pharma': 'Healthcare', 'health': 'Healthcare',
    'metals': 'Metals & Mining', 'mining': 'Metals & Mining',
    'oil': 'Oil Gas & Consumable Fuels', 'energy': 'Oil Gas & Consumable Fuels',
    'telecom': 'Telecommunication', 'cement': 'Construction Materials',
}


def resolve_sector(text: str) -> str:
    known = sectors()
    t = text.strip().lower()
    for s in known:
        if s.lower() == t:
            return s
    if t in SECTOR_ALIASES:
        return SECTOR_ALIASES[t]
    partial = [s for s in known if t in s.lower()]
    if len(partial) == 1:
        return partial[0]
    raise ToolError(f'Unknown sector "{text}". Use one of: {", ".join(known)}.')


def resolve_stock(text: str) -> Stock:
    """Accept an NSE symbol (TCS) or part of a company name (Reliance, HDFC Bank)."""
    t = text.strip()
    stock = Stock.objects.filter(symbol__iexact=t).first()
    if stock:
        return stock
    matches = list(Stock.objects.filter(Q(name__icontains=t) | Q(symbol__icontains=t)))
    if len(matches) == 1:
        return matches[0]
    if matches:
        options = ', '.join(f'{s.symbol} ({s.name})' for s in matches[:8])
        raise ToolError(f'"{text}" matches several stocks: {options}. Use the exact symbol.')
    raise ToolError(f'No Nifty 50 stock matches "{text}". This project only has the 50 Nifty 50 stocks.')


def trading_days() -> list[date]:
    """Every date any stock traded, oldest first."""
    return list(Candle.objects.values_list('date', flat=True).distinct().order_by('date'))


def pct(new, old) -> float:
    return round((float(new) / float(old) - 1) * 100, 2)


def as_int(value, name, lo, hi) -> int:
    try:
        n = int(float(value))
    except (TypeError, ValueError):
        raise ToolError(f'{name} must be a whole number.')
    if not lo <= n <= hi:
        raise ToolError(f'{name} must be between {lo} and {hi}.')
    return n


def as_float(value, name) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        raise ToolError(f'{name} must be a number.')


# ---------- tools ----------

def get_price_history(symbol: str, days: int = 20, end_date: str | None = None) -> dict:
    stock = resolve_stock(symbol)
    days = as_int(days, 'days', 1, MAX_HISTORY_DAYS)
    first = stock.candles.order_by('date').values_list('date', flat=True).first()
    last = stock.candles.order_by('-date').values_list('date', flat=True).first()
    available = {'from': str(first), 'to': str(last)}

    qs = stock.candles.all()
    if end_date:
        try:
            end = date.fromisoformat(end_date)
        except ValueError:
            raise ToolError('end_date must be YYYY-MM-DD.')
        if end < first or end > last:
            # Say so plainly, so the model can answer "I don't have that".
            return {'symbol': stock.symbol, 'name': stock.name, 'data_available': available,
                    'date_range': None, 'stocks_checked': 1, 'candles': [],
                    'note': f'No data for {end_date}: this stock has data only from {first} to {last}.'}
        qs = qs.filter(date__lte=end)

    rows = list(qs.order_by('-date')[:days + 1].values('date', 'open', 'high', 'low', 'close', 'volume'))
    rows.reverse()
    candles = []
    for prev, r in zip([None] + rows[:-1], rows):
        candles.append({
            'date': str(r['date']), 'open': float(r['open']), 'high': float(r['high']),
            'low': float(r['low']), 'close': float(r['close']), 'volume': r['volume'],
            'change_pct': pct(r['close'], prev['close']) if prev else None,
        })
    # The extra (oldest) row is the starting point: "change over N days" = close N trading days
    # before the last day -> last close, the same rule screen_stocks uses. Its own row isn't shown.
    base = candles[0]
    if len(candles) > days:
        candles = candles[1:]
    # Spell out both ends of the change. Without this, a model once quoted the first SHOWN day's
    # price next to a % measured from the day before it: a wrong pair of numbers.
    change = None
    if base is not candles[-1]:
        change = {'from_date': base['date'], 'from_close': base['close'],
                  'to_date': candles[-1]['date'], 'to_close': candles[-1]['close'],
                  'pct': pct(candles[-1]['close'], base['close'])}
    return {
        'symbol': stock.symbol, 'name': stock.name, 'sector': stock.sector,
        'data_available': available,
        'date_range': {'from': base['date'], 'to': candles[-1]['date']},
        'stocks_checked': 1,
        'change': change,
        'candles': candles,
    }


def screen_stocks(sector: str | None = None, min_change_pct=None, max_change_pct=None,
                  period_days: int = 5, min_volume_ratio=None) -> dict:
    period_days = as_int(period_days, 'period_days', 1, MAX_PERIOD_DAYS)
    lo, hi = as_float(min_change_pct, 'min_change_pct'), as_float(max_change_pct, 'max_change_pct')
    min_vr = as_float(min_volume_ratio, 'min_volume_ratio')
    sector_name = resolve_sector(sector) if sector else None

    # The period is counted in trading days, ending on the latest day in the data.
    # Change = close on the last day vs close `period_days` trading days earlier.
    days = trading_days()
    if len(days) <= period_days:
        raise ToolError('Not enough history for that period.')
    end, start = days[-1], days[-1 - period_days]

    stocks = Stock.objects.order_by('symbol')
    if sector_name:
        stocks = stocks.filter(sector=sector_name)
    stocks = list(stocks)
    closes = {(c.stock_id, c.date): c.close
              for c in Candle.objects.filter(stock__in=stocks, date__in=[start, end])}
    vol_ratio = dict(Feature.objects.filter(stock__in=stocks, date=end)
                     .values_list('stock_id', 'volume_ratio'))

    matches, missing = [], []
    for s in stocks:
        a, b = closes.get((s.id, start)), closes.get((s.id, end))
        if a is None or b is None:
            missing.append(s.symbol)  # e.g. listed after `start`
            continue
        change = pct(b, a)
        vr = vol_ratio.get(s.id)
        if lo is not None and change < lo:
            continue
        if hi is not None and change > hi:
            continue
        if min_vr is not None and (vr is None or vr < min_vr):
            continue
        matches.append({'symbol': s.symbol, 'name': s.name, 'sector': s.sector,
                        'change_pct': change, 'start_close': float(a), 'end_close': float(b),
                        'volume_ratio': round(vr, 2) if vr is not None else None})
    matches.sort(key=lambda m: m['change_pct'])
    return {
        'filters': {'sector': sector_name, 'min_change_pct': lo, 'max_change_pct': hi,
                    'period_days': period_days, 'min_volume_ratio': min_vr},
        'date_range': {'from': str(start), 'to': str(end)},
        'stocks_checked': len(stocks) - len(missing),
        'skipped_no_data': missing,
        'matches': matches,
    }


# ---------- display tables for the chat panel ----------

def _display_history(r: dict) -> dict | None:
    if not r.get('candles'):
        return None
    return {'columns': ['Date', 'Close', 'Change %', 'Volume'],
            'rows': [[c['date'], c['close'], c['change_pct'], c['volume']] for c in r['candles'][-10:]]}


def _display_screen(r: dict) -> dict | None:
    if not r['matches']:
        return None
    return {'columns': ['Symbol', 'Change %', 'From', 'To', 'Vol ratio'],
            'rows': [[m['symbol'], m['change_pct'], m['start_close'], m['end_close'], m['volume_ratio']]
                     for m in r['matches'][:15]]}


# ---------- plain-English descriptions for the chat panel ----------
# Built from the arguments that were actually used (as the tool returned them), so the
# sentence always matches what ran. The exact call is still shown behind a toggle in the UI.

def _num(x: float) -> str:
    return f'{x:g}'


def _describe_history(r: dict) -> str:
    if not r.get('candles'):
        return f"Looked up {r['name']} ({r['symbol']}) prices. {r['note']}"
    n = len(r['candles'])
    return f"Fetched daily prices for {r['name']} ({r['symbol']}), last {n} trading day{'s' if n != 1 else ''}."


def _describe_screen(r: dict) -> str:
    f = r['filters']
    who = f"{f['sector']} stocks" if f['sector'] else 'all Nifty 50 stocks'
    lo, hi = f['min_change_pct'], f['max_change_pct']
    if lo is not None and hi is not None:
        what = f'a change between {_num(lo)}% and {_num(hi)}%'
    elif hi is not None:
        what = f'a fall of at least {_num(-hi)}%' if hi < 0 else f'a change of at most +{_num(hi)}%'
    elif lo is not None:
        what = f'a rise of at least {_num(lo)}%' if lo > 0 else f'a change of at least {_num(lo)}%'
    else:
        what = 'their price change'
    days = f['period_days']
    text = f"Checked {who} for {what} over the last {days} trading day{'s' if days != 1 else ''}"
    if f['min_volume_ratio'] is not None:
        text += f", with volume at least {_num(f['min_volume_ratio'])}× the 20-day average"
    n = len(r['matches'])
    return f"{text}. {n} match{'es' if n != 1 else ''}."


# ---------- registry ----------

@dataclass(frozen=True)
class Tool:
    spec: ToolSpec
    fn: Callable[..., dict]
    display: Callable[[dict], dict | None]
    describe: Callable[[dict], str]


def build_tools() -> dict[str, Tool]:
    """Built per request so the sector list in the description always matches the DB."""
    sector_list = ', '.join(sectors())
    return {t.spec.name: t for t in [
        Tool(ToolSpec(
            name='get_price_history',
            description=(
                'Daily candles (open, high, low, close, volume, % change from the previous close) '
                'for ONE Nifty 50 stock, ending on the latest day in the data, or on end_date if given. '
                'Also returns `change`: the % move from the close `days` trading days before the last '
                'day to the last close, with both dates and prices (quote those together), and the '
                'dates this stock has data for. Use for questions about one stock\'s recent prices or '
                'its price on a date.'),
            parameters={
                'type': 'object',
                'properties': {
                    'symbol': {'type': 'string', 'description': 'NSE symbol (e.g. TCS, RELIANCE) or company name.'},
                    'days': {'type': 'integer', 'description': f'Trading days to return, 1 to {MAX_HISTORY_DAYS}. Default 20.'},
                    'end_date': {'type': 'string', 'description': 'Optional last date, YYYY-MM-DD.'},
                },
                'required': ['symbol'],
            }), get_price_history, _display_history, _describe_history),
        Tool(ToolSpec(
            name='screen_stocks',
            description=(
                'Find Nifty 50 stocks by % price change over the last `period_days` trading days '
                '(close on the latest day vs close period_days trading days earlier), optionally in '
                'one sector and with volume above its 20-day average. "This week" = period_days 5; '
                '"fell more than 3%" = max_change_pct -3; "rose more than 2%" = min_change_pct 2. '
                f'Sectors: {sector_list}.'),
            parameters={
                'type': 'object',
                'properties': {
                    'sector': {'type': 'string', 'description': 'Optional sector name from the list.'},
                    'min_change_pct': {'type': 'number', 'description': 'Keep stocks whose change is at least this, in %.'},
                    'max_change_pct': {'type': 'number', 'description': 'Keep stocks whose change is at most this, in %.'},
                    'period_days': {'type': 'integer', 'description': f'Trading days, 1 to {MAX_PERIOD_DAYS}. Default 5.'},
                    'min_volume_ratio': {'type': 'number', 'description': "Latest day's volume / its 20-day average must be at least this (e.g. 1.5)."},
                },
                'required': [],
            }), screen_stocks, _display_screen, _describe_screen),
    ]}


def latest_data_date() -> date | None:
    return Candle.objects.aggregate(d=Max('date'))['d']
