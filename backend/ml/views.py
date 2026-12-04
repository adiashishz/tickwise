import json

from django.db.models import Max
from rest_framework.decorators import api_view
from rest_framework.exceptions import NotFound
from rest_framework.response import Response

from market.models import Stock
from ml.management.commands.train_model import RESULTS
from ml.models import Feature, Prediction
from ml.train import LEVEL_LABELS

# The inputs shown on the model card, in plain words. All come from the features table.
CARD_INPUTS = {
    'vol_20': 'Jumpiness, last 20 days',
    'range_ratio': "Today's high-low range vs usual",
    'volume_ratio': 'Volume vs 20-day average',
    'ret_5': 'Change over 5 days',
}


def _model_summary() -> dict | None:
    """Test-year scores for the card, straight from train_model's results file."""
    if not RESULTS.exists():
        return None
    r = json.loads(RESULTS.read_text())
    chosen = r['scores'][r['chosen_label']]
    dumb = r['scores']['Tomorrow like today']
    return {
        'version': r['version'],
        'kind': r['chosen_label'],
        'trained_through': r['train']['to'],
        'test_from': r['test']['from'],
        'test_to': r['test']['to'],
        'test_yes_share': r['test']['yes_share'],
        'auc': chosen['auc'],
        'dumb_auc': dumb['auc'],
        'precision_at_same_rate': chosen['precision_at_same_rate'],
        'dumb_precision': dumb['precision'],
        'levels_on_test': r['levels_on_test'],
    }


@api_view(['GET'])
def predictions(request):
    """Latest model call per stock: /api/predictions, or /api/predictions?symbol=RELIANCE"""
    summary = _model_summary()
    qs = Prediction.objects.select_related('stock')
    if summary:
        qs = qs.filter(model_version=summary['version'])

    symbol = request.query_params.get('symbol')
    if symbol:
        if not Stock.objects.filter(symbol=symbol.upper()).exists():
            raise NotFound(f'Unknown symbol: {symbol}')
        qs = qs.filter(stock__symbol=symbol.upper())

    latest = qs.values('stock_id').annotate(last=Max('date'))
    wanted = {(x['stock_id'], x['last']) for x in latest}
    preds = [p for p in qs.filter(date__in={d for _, d in wanted}) if (p.stock_id, p.date) in wanted]
    if symbol and not preds:
        raise NotFound(f'No prediction for {symbol} yet')

    feats = {
        (f.stock_id, f.date): f
        for f in Feature.objects.filter(stock_id__in=[p.stock_id for p in preds],
                                        date__in={p.date for p in preds})
    }

    out = []
    for p in sorted(preds, key=lambda p: p.stock.symbol):
        f = feats.get((p.stock_id, p.date))
        out.append({
            'symbol': p.stock.symbol,
            'as_of': p.date,  # the call is for the next trading day after this
            'probability': round(p.probability, 4),
            'level': p.level,
            'label': LEVEL_LABELS[p.level],
            'usual_move': round(f.usual_move, 5) if f else None,
            'inputs': [
                {'key': k, 'label': label, 'value': round(getattr(f, k), 5)}
                for k, label in CARD_INPUTS.items()
            ] if f else [],
        })
    return Response({'model': summary, 'predictions': out})
