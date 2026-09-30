from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [('trading', '0005_product_display_order'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.AddField(model_name='contractrevision', name='generation_snapshot',
                            field=models.JSONField(default=dict, blank=True)),
        migrations.CreateModel(
            name='OrderContractDetails',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('values', models.JSONField(default=dict, blank=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('order', models.OneToOneField(on_delete=django.db.models.deletion.PROTECT,
                                               related_name='contract_details', to='trading.order')),
                ('updated_by', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,
                                                 related_name='+', to=settings.AUTH_USER_MODEL)),
            ],
        ),
    ]
