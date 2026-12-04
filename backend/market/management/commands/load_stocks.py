"""Load the official Nifty 50 list (niftyindices.com CSV) into the stocks table.

    uv run python manage.py load_stocks ../data/reference/ind_nifty50list.csv
"""

import csv
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from market.models import Stock

REQUIRED_COLUMNS = {'Company Name', 'Industry', 'Symbol'}


class Command(BaseCommand):
    help = 'Load the official Nifty 50 constituents CSV into the stocks table.'

    def add_arguments(self, parser):
        parser.add_argument('csv_path', type=Path)

    def handle(self, *args, csv_path: Path, **options):
        if not csv_path.exists():
            raise CommandError(f'{csv_path} not found')

        with csv_path.open(newline='', encoding='utf-8-sig') as f:
            reader = csv.DictReader(f)
            missing = REQUIRED_COLUMNS - set(reader.fieldnames or [])
            if missing:
                raise CommandError(f'CSV is missing columns: {sorted(missing)}')
            rows = [r for r in reader if r['Symbol'].strip()]

        created = updated = 0
        with transaction.atomic():
            for row in rows:
                _, was_created = Stock.objects.update_or_create(
                    symbol=row['Symbol'].strip(),
                    defaults={
                        'name': row['Company Name'].strip(),
                        'sector': row['Industry'].strip(),
                    },
                )
                created += was_created
                updated += not was_created

        listed = {r['Symbol'].strip() for r in rows}
        stale = Stock.objects.exclude(symbol__in=listed).values_list('symbol', flat=True)
        if stale:
            self.stdout.write(self.style.WARNING(
                f'In the database but not in this list (left as is): {", ".join(stale)}'
            ))

        self.stdout.write(self.style.SUCCESS(
            f'{len(rows)} stocks in list: {created} created, {updated} updated. '
            f'Total in table: {Stock.objects.count()}'
        ))
