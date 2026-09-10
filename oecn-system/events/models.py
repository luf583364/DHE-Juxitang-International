from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class AuditQuerySet(models.QuerySet):
    def bulk_create(self, objs, *args, **kwargs):
        raise ValidationError('audit_use_event_service', code='audit_use_event_service')

    def bulk_update(self, objs, fields, batch_size=None):
        raise ValidationError('audit_read_only', code='audit_read_only')

    def update(self, **kwargs):
        raise ValidationError('audit_read_only', code='audit_read_only')

    def delete(self):
        raise ValidationError('audit_read_only', code='audit_read_only')


class AuditEvent(models.Model):
    """Append-only through the application, not tamper-proof against a database owner."""
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    company = models.ForeignKey('accounts.Company', null=True, blank=True, on_delete=models.PROTECT)
    action = models.CharField(max_length=100)
    target = models.CharField(max_length=200)
    version = models.PositiveIntegerField(null=True, blank=True)
    detail = models.JSONField(default=dict, blank=True)
    event_key = models.CharField(max_length=240, null=True, blank=True, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    objects = AuditQuerySet.as_manager()

    class Meta:
        ordering = ['-id']

    def save(self, *args, **kwargs):
        if not self._state.adding or (self.pk is not None and type(self).objects.filter(pk=self.pk).exists()):
            raise ValidationError('audit_read_only', code='audit_read_only')
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError('audit_read_only', code='audit_read_only')


class Notification(models.Model):
    event = models.ForeignKey(AuditEvent, on_delete=models.PROTECT)
    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-id']
        constraints = [models.UniqueConstraint(fields=['event', 'recipient'], name='notification_event_recipient')]


class TestMail(models.Model):
    """Private database outbox; never passed to an email transport."""
    event = models.ForeignKey(AuditEvent, on_delete=models.PROTECT)
    recipient = models.EmailField()
    subject = models.CharField(max_length=200)
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-id']
        constraints = [models.UniqueConstraint(fields=['event', 'recipient'], name='test_mail_event_recipient')]
