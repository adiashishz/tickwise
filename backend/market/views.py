from datetime import date

from django.db import connection
from rest_framework.decorators import api_view
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response

from market.models import Candle, Stock

# Latest two closes per stock in one query, so the watchlist can show the day's change.
WATCHLIST_SQL = """
SELECT s.symbol, s.name, s.sector, s.history_start,
       MAX(c.date)  FILTER (WHERE c.rn = 1) AS last_date,
       MAX(c.close) FILTER (WHERE c.rn = 1) AS last_close,
       MAX(c.close) FILTER (WHERE c.rn = 2) AS prev_close
FROM stocks s
LEFT JOIN (
    SELECT stock_id, date, close,
           ROW_NUMBER() OVER (PARTITION BY stock_id ORDER BY date DESC) AS rn
    FROM candles
) c ON c.stock_id = s.id AND c.rn <= 2
GROUP BY s.id
ORDER BY s.symbol
"""


@api_view(['GET'])
def stocks(request):
    """Watchlist: every stock with its latest close and the day's change."""
    with connection.cursor() as cur:
        cur.execute(WATCHLIST_SQL)
        rows = cur.fetchall()

    out = []
    for symbol, name, sector, history_start, last_date, last_close, prev_close in rows:
        change = change_pct = None
        if last_close is not None and prev_close:
            change = float(last_close - prev_close)
            change_pct = float((last_close / prev_close - 1) * 100)
        out.append({
            'symbol': symbol,
            'name': name,
            'sector': sector,
            'history_start': history_start,
            'last_date': last_date,
            'last_close': float(last_close) if last_close is not None else None,
            'change': round(change, 2) if change is not None else None,
            'change_pct': round(change_pct, 2) if change_pct is not None else None,
        })
    return Response(out)


def _parse_date(value: str | None, name: str) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise ValidationError({name: 'Use YYYY-MM-DD.'})


@api_view(['GET'])
def candles(request):
    """Daily candles for one stock: /api/candles?symbol=RELIANCE&from=2025-01-01&to=2025-12-31"""
    symbol = request.query_params.get('symbol')
    if not symbol:
        raise ValidationError({'symbol': 'Required.'})
    try:
        stock = Stock.objects.get(symbol=symbol.upper())
    except Stock.DoesNotExist:
        raise NotFound(f'Unknown symbol: {symbol}')

    qs = Candle.objects.filter(stock=stock)
    start = _parse_date(request.query_params.get('from'), 'from')
    end = _parse_date(request.query_params.get('to'), 'to')
    if start:
        qs = qs.filter(date__gte=start)
    if end:
        qs = qs.filter(date__lte=end)

    rows = qs.order_by('date').values_list('date', 'open', 'high', 'low', 'close', 'volume')
    return Response({
        'symbol': stock.symbol,
        'name': stock.name,
        'sector': stock.sector,
        'candles': [
            {
                'time': d.isoformat(),
                'open': float(o),
                'high': float(h),
                'low': float(l),
                'close': float(c),
                'volume': v,
            }
            for d, o, h, l, c, v in rows
        ],
    })
