from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class QuoteQuerySet(models.QuerySet):
    def update(self, **kwargs):
        if set(kwargs) - {'status', 'published_at'}:
            raise ValidationError('quote_read_only', code='quote_read_only')
        return super().update(**kwargs)

    def delete(self):
        raise ValidationError('quote_read_only', code='quote_read_only')


class QuoteRevision(models.Model):
    inquiry = models.ForeignKey('trading.Inquiry', on_delete=models.PROTECT, related_name='quotes')
    version = models.PositiveIntegerField()
    inquiry_revision = models.PositiveIntegerField()
    status = models.CharField(max_length=12, default='draft', choices=[
        ('draft', 'Draft'), ('published', 'Published'), ('superseded', 'Superseded'),
        ('withdrawn', 'Withdrawn'), ('accepted', 'Accepted')])
    quantity_milli = models.PositiveBigIntegerField(null=True, blank=True)
    unit = models.CharField(max_length=2)
    currency = models.CharField(max_length=3)
    unit_price_10000 = models.PositiveBigIntegerField(null=True, blank=True)
    total_minor = models.PositiveBigIntegerField(null=True, blank=True)
    terms = models.JSONField(default=dict)
    expires_at = models.DateTimeField(null=True, blank=True)
    product_snapshot = models.JSONField(null=True, blank=True)
    inquiry_snapshot = models.JSONField()
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)
    published_at = models.DateTimeField(null=True, blank=True)
    objects = QuoteQuerySet.as_manager()

    class Meta:
        ordering = ['-version']
        constraints = [
            models.UniqueConstraint(fields=['inquiry', 'version'], name='quote_inquiry_version'),
            models.UniqueConstraint(fields=['inquiry'], condition=models.Q(status='published'), name='one_published_quote'),
            models.CheckConstraint(condition=models.Q(status='draft') | models.Q(
                quantity_milli__gt=0, quantity_milli__isnull=False,
                unit_price_10000__gt=0, unit_price_10000__isnull=False,
                total_minor__isnull=False, expires_at__isnull=False),
                name='published_quote_complete'),
        ]

    def save(self, *args, **kwargs):
        if not self._state.adding or (self.pk and type(self).objects.filter(pk=self.pk).exists()):
            raise ValidationError('quote_read_only', code='quote_read_only')
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError('quote_read_only', code='quote_read_only')


class OrderQuerySet(models.QuerySet):
    def update(self, **kwargs):
        if set(kwargs) & {'snapshot', 'company', 'company_id', 'inquiry', 'inquiry_id',
                          'accepted_quote', 'accepted_quote_id', 'source', 'request_id', 'created_by', 'created_by_id', 'created_at'}:
            raise ValidationError('order_snapshot_read_only', code='order_snapshot_read_only')
        return super().update(**kwargs)

    def delete(self):
        raise ValidationError('order_snapshot_read_only', code='order_snapshot_read_only')


class Order(models.Model):
    source = models.CharField(max_length=12, default='inquiry', choices=[('inquiry','Inquiry'),('direct','Direct')])
    request_id = models.UUIDField(null=True, blank=True, unique=True)
    company = models.ForeignKey('accounts.Company', on_delete=models.PROTECT, related_name='orders')
    inquiry = models.OneToOneField('trading.Inquiry', null=True, blank=True, on_delete=models.PROTECT, related_name='order')
    accepted_quote = models.OneToOneField(QuoteRevision, null=True, blank=True, on_delete=models.PROTECT, related_name='order')
    snapshot = models.JSONField()
    status = models.CharField(max_length=24, default='pending_contract', choices=[
        ('pending_contract', 'Pending contract'), ('pending_sales_review', 'Pending sales review'),
        ('executing', 'Executing'), ('direct_draft','Direct draft'), ('completed','Completed'), ('cancel_pending', 'Cancellation requested'), ('cancelled', 'Cancelled')])
    revision = models.PositiveIntegerField(default=1)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)
    objects = OrderQuerySet.as_manager()

    class Meta:
        ordering = ['-id']
        constraints = [models.CheckConstraint(condition=(
            models.Q(source='direct',inquiry__isnull=True,accepted_quote__isnull=True) |
            models.Q(source='inquiry',inquiry__isnull=False,accepted_quote__isnull=False)),
            name='order_source_links')]

    def save(self, *args, **kwargs):
        if not self._state.adding or (self.pk and type(self).objects.filter(pk=self.pk).exists()):
            before = type(self).objects.get(pk=self.pk)
            if any(getattr(before, field) != getattr(self, field) for field in
                   ('snapshot', 'company_id', 'inquiry_id', 'accepted_quote_id', 'source', 'request_id', 'created_by_id', 'created_at')):
                raise ValidationError('order_snapshot_read_only', code='order_snapshot_read_only')
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError('order_snapshot_read_only', code='order_snapshot_read_only')
