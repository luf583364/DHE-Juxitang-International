from django.conf import settings
from django.db import models


class StoredDocument(models.Model):
    class Kind(models.TextChoices):
        LICENSE = 'license', 'Business license'
        REGISTRATION = 'registration', 'Registration certificate'
        CHARTER = 'charter', 'Articles of association'
        OWNERS = 'owners', 'Ownership document'
        BANK = 'bank', 'Bank document'
        OTHER = 'other', 'Other company document'
        CONTRACT = 'contract', 'Contract'
        PRODUCT = 'product', 'Product technical attachment'

    company = models.ForeignKey('accounts.Company', null=True, blank=True, on_delete=models.PROTECT)
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    kind = models.CharField(max_length=16, choices=Kind.choices)
    original_name = models.CharField(max_length=200)
    storage_name = models.CharField(max_length=36, unique=True)
    content_type = models.CharField(max_length=32)
    size = models.PositiveIntegerField()
    sha256 = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=(models.Q(kind='product', company__isnull=True)
                                              | (~models.Q(kind='product') & models.Q(company__isnull=False))),
                                   name='document_company_or_product'),
            models.CheckConstraint(condition=models.Q(size__gt=0, size__lte=10 * 1024 * 1024),
                                   name='document_size_limit'),
        ]
