"""Run the saved model on each stock's latest day and store the call in the predictions table.

    uv run python manage.py predict

Daily order: download/load prices -> build_features -> predict.
"""

import joblib
import pandas as pd
from django.core.management.base import BaseCommand, CommandError
from django.db.models import Max

from ml.models import Feature, Prediction
from ml.train import to_level

from .train_model import ARTIFACT


class Command(BaseCommand):
    help = "Store the saved model's call for every stock's latest day."

    def handle(self, *args, **options):
        if not ARTIFACT.exists():
            raise CommandError(f'{ARTIFACT} not found; run train_model first')
        saved = joblib.load(ARTIFACT)
        model, inputs, cutoffs, version = saved['model'], saved['inputs'], saved['level_cutoffs'], saved['version']

        # Each stock's most recent feature row (the day we have a close for, but no tomorrow yet).
        latest = Feature.objects.values('stock_id').annotate(last=Max('date'))
        rows = []
        for item in latest:
            f = Feature.objects.get(stock_id=item['stock_id'], date=item['last'])
            rows.append({'stock_id': f.stock_id, 'date': f.date, **{c: getattr(f, c) for c in inputs}})
        if not rows:
            raise CommandError('features table is empty; run build_features first')

        df = pd.DataFrame(rows)
        probs = model.predict_proba(df[inputs])[:, 1]

        objs = [
            Prediction(stock_id=r.stock_id, date=r.date, probability=float(p),
                       level=to_level(float(p), cutoffs), model_version=version)
            for r, p in zip(df.itertuples(index=False), probs)
        ]
        Prediction.objects.bulk_create(
            objs, update_conflicts=True,
            unique_fields=['stock', 'date', 'model_version'],
            update_fields=['probability', 'level', 'created_at'],
        )

        counts = pd.Series([o.level for o in objs]).value_counts().sort_index()
        self.stdout.write(self.style.SUCCESS(
            f'Stored {len(objs)} predictions ({version}) as of {df["date"].max()}. '
            f'Levels: ' + ', '.join(f'{lv}: {n}' for lv, n in counts.items())
        ))
