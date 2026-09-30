from django.db import migrations, models


def preserve_creation_order(apps, schema_editor):
    Product = apps.get_model('trading', 'Product')
    for position, product_id in enumerate(Product.objects.order_by('pk').values_list('pk', flat=True), start=1):
        Product.objects.filter(pk=product_id).update(display_order=position)


class Migration(migrations.Migration):
    dependencies = [('trading', '0004_contracts_changes_cancellations')]

    operations = [
        migrations.AddField(
            model_name='product',
            name='display_order',
            field=models.PositiveIntegerField(blank=True, db_index=True, null=True),
        ),
        migrations.RunPython(preserve_creation_order, migrations.RunPython.noop),
    ]
