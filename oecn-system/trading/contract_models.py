from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class FrozenQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise ValidationError('contract_history_read_only', code='contract_history_read_only')

    def delete(self):
        raise ValidationError('contract_history_read_only', code='contract_history_read_only')

    def bulk_update(self, objs, fields, batch_size=None):
        raise ValidationError('contract_history_read_only', code='contract_history_read_only')


class FrozenRecord(models.Model):
    objects = FrozenQuerySet.as_manager()

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        if not self._state.adding or (self.pk and type(self).objects.filter(pk=self.pk).exists()):
            raise ValidationError('contract_history_read_only', code='contract_history_read_only')
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError('contract_history_read_only', code='contract_history_read_only')


class OrderRevision(FrozenRecord):
    order = models.ForeignKey('trading.Order', on_delete=models.PROTECT, related_name='commercial_revisions')
    version = models.PositiveIntegerField()
    snapshot = models.JSONField()
    differences = models.JSONField(default=dict, blank=True)
    reason = models.TextField(max_length=2000, blank=True)
    proposed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['version']
        constraints = [models.UniqueConstraint(fields=['order', 'version'], name='order_commercial_version')]


class ContractRevision(FrozenRecord):
    order = models.ForeignKey('trading.Order', on_delete=models.PROTECT, related_name='contracts')
    version = models.PositiveIntegerField()
    order_revision = models.ForeignKey(OrderRevision, on_delete=models.PROTECT, related_name='contracts')
    document = models.ForeignKey('documents.StoredDocument', on_delete=models.PROTECT, related_name='+')
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)
    reason = models.TextField(max_length=2000, blank=True)

    class Meta:
        ordering = ['version']
        constraints = [models.UniqueConstraint(fields=['order', 'version'], name='order_contract_version')]


class Confirmation(FrozenRecord):
    contract = models.OneToOneField(ContractRevision, on_delete=models.PROTECT, related_name='confirmation')
    customer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)


class CancellationRequest(models.Model):
    order = models.ForeignKey('trading.Order', on_delete=models.PROTECT, related_name='cancellation_requests')
    based_on_revision = models.PositiveIntegerField()
    reason = models.TextField(max_length=2000)
    state = models.CharField(max_length=12, default='pending', choices=[
        ('pending', 'Pending'), ('approved', 'Approved'), ('rejected', 'Rejected')])
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name='+')
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_reason = models.TextField(max_length=2000, blank=True)

    class Meta:
        ordering = ['id']
        constraints = [models.UniqueConstraint(fields=['order'], condition=models.Q(state='pending'),
                                               name='one_pending_cancellation')]
