from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Max
from trading.models import Product


class Command(BaseCommand):
    help = 'Insert the five known grades only; never overwrite administrator edits or invent specifications.'

    @transaction.atomic
    def handle(self, **options):
        created = 0
        next_order = (Product.objects.aggregate(last=Max('display_order'))['last'] or 0) + 1
        for model, family in [('PPH Y40', 'pp'), ('PPH Y26', 'pp'), ('PPH Y16', 'pp'),
                              ('OEGQ800', 'cf'), ('OEGQ1000', 'cf')]:
            _, fresh = Product.objects.get_or_create(model=model, defaults={
                'family': family, 'name_en': model, 'name_zh': model, 'unit': 'kg',
                'display_order': next_order})
            created += fresh
            if fresh:
                next_order += 1
        self.stdout.write(f'{created} products created; existing products preserved.')
