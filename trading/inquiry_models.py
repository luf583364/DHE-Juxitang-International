from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class Inquiry(models.Model):
    company = models.ForeignKey('accounts.Company', on_delete=models.PROTECT, related_name='inquiries')
    product = models.ForeignKey('trading.Product', null=True, blank=True, on_delete=models.PROTECT)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    status = models.CharField(max_length=12, default='draft', choices=[
        ('draft', 'Draft'), ('submitted', 'Submitted'), ('ordered', 'Ordered')])
    quantity_milli = models.PositiveBigIntegerField(null=True, blank=True)
    unit = models.CharField(max_length=2, choices=[('kg', 'kg'), ('t', 't')], default='kg')
    currency = models.CharField(max_length=3, choices=[('USD', 'USD'), ('CNY', 'CNY'), ('EUR', 'EUR')], default='USD')
    target_price_10000 = models.PositiveBigIntegerField(null=True, blank=True)
    budget_minor = models.PositiveBigIntegerField(null=True, blank=True)
    details = models.JSONField(default=dict, blank=True)
    revision = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    submitted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-id']
        constraints = [models.CheckConstraint(condition=models.Q(quantity_milli__isnull=True)
                        | models.Q(quantity_milli__gt=0), name='inquiry_positive_quantity')]


class InquiryHistoryQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise ValidationError('inquiry_history_read_only', code='inquiry_history_read_only')

    def delete(self):
        raise ValidationError('inquiry_history_read_only', code='inquiry_history_read_only')

    def bulk_update(self, objs, fields, batch_size=None):
        raise ValidationError('inquiry_history_read_only', code='inquiry_history_read_only')


class InquiryHistory(models.Model):
    inquiry = models.ForeignKey(Inquiry, on_delete=models.PROTECT)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)
    objects = InquiryHistoryQuerySet.as_manager()

    class Meta:
        abstract = True
        ordering = ['id']

    def save(self, *args, **kwargs):
        if not self._state.adding or (self.pk and type(self).objects.filter(pk=self.pk).exists()):
            raise ValidationError('inquiry_history_read_only', code='inquiry_history_read_only')
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError('inquiry_history_read_only', code='inquiry_history_read_only')


class InquiryRevision(InquiryHistory):
    revision = models.PositiveIntegerField()
    snapshot = models.JSONField()
    kind = models.CharField(max_length=24, choices=[('submitted', 'Submitted'), ('product_clarified', 'Product clarified')])
    note = models.TextField(max_length=4000, blank=True)

    class Meta:
        ordering = ['revision']
        constraints = [models.UniqueConstraint(fields=['inquiry', 'revision'], name='inquiry_revision_unique')]


class InquiryChangeRequest(InquiryHistory):
    based_on_revision = models.PositiveIntegerField()
    note = models.TextField(max_length=4000)
