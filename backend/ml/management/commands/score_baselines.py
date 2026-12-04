"""Score the two dumb guesses on the test year. Any real model must beat these (Day 4).

    uv run python manage.py score_baselines

Writes the numbers to ml/results/baselines.json (scores only, no price data).
"""

import json
from pathlib import Path

from django.core.management.base import BaseCommand

from ml.dataset import load_features, time_split
from ml.evaluate import format_table, score

RESULTS = Path(__file__).resolve().parents[2] / 'results' / 'baselines.json'


class Command(BaseCommand):
    help = 'Score the dumb-guess baselines on the held-out final year.'

    def handle(self, *args, **options):
        split = time_split(load_features())
        train, test = split.train, split.test
        y = test['target']

        # Dumb guess 1: always give the answer that was more common in TRAINING.
        # (Chosen from training only; peeking at the test year to pick it would be cheating.)
        majority = bool(train['target'].mean() >= 0.5)
        guess_majority = [majority] * len(test)

        # Dumb guess 2: tomorrow will be like today. Big day today -> say big day tomorrow.
        guess_persistence = test['today_big'].tolist()

        results = {
            f'Always "{"yes" if majority else "no"}"': score(y, guess_majority, guess_majority),
            'Tomorrow like today': score(y, guess_persistence, guess_persistence),
        }

        info = {
            'split_date': split.split_date.isoformat(),
            'train_rows': len(train),
            'train_dates': [train['date'].min().isoformat(), train['date'].max().isoformat()],
            'test_rows': len(test),
            'test_dates': [test['date'].min().isoformat(), test['date'].max().isoformat()],
            'yes_share_train': round(float(train['target'].mean()), 4),
            'yes_share_test': round(float(y.mean()), 4),
        }

        self.stdout.write(
            f'Train: {info["train_rows"]} rows, {info["train_dates"][0]} to {info["train_dates"][1]} '
            f'("yes" on {info["yes_share_train"]:.1%})\n'
            f'Test:  {info["test_rows"]} rows, {info["test_dates"][0]} to {info["test_dates"][1]} '
            f'("yes" on {info["yes_share_test"]:.1%})\n'
        )
        self.stdout.write(format_table(results))

        RESULTS.parent.mkdir(exist_ok=True)
        RESULTS.write_text(json.dumps({'data': info, 'baselines': results}, indent=2) + '\n')
        self.stdout.write(self.style.SUCCESS(f'\nSaved {RESULTS.relative_to(Path.cwd())}'))
