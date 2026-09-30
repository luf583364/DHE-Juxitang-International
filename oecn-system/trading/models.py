from django.conf import settings
from django.db import models


class Product(models.Model):
    model = models.CharField(max_length=80, unique=True)
    family = models.CharField(max_length=2, choices=[('pp', 'Polypropylene'), ('cf', 'Carbon fiber')])
    name_en = models.CharField(max_length=200)
    name_zh = models.CharField(max_length=200)
    description_en = models.TextField(blank=True, max_length=12000)
    description_zh = models.TextField(blank=True, max_length=12000)
    unit = models.CharField(max_length=12, choices=[('kg', 'kg'), ('t', 't')], default='kg')
    contract_origin = models.CharField(max_length=200, blank=True)
    contract_hs_code = models.CharField(max_length=60, blank=True)
    contract_packing = models.CharField(max_length=500, blank=True)
    is_active = models.BooleanField(default=True)
    technical_document = models.ForeignKey('documents.StoredDocument', null=True, blank=True,
                                          on_delete=models.PROTECT, related_name='products')
    revision = models.PositiveIntegerField(default=1)
    display_order = models.PositiveIntegerField(null=True, blank=True, db_index=True)

    def __str__(self):
        return self.model


class CompanySubmission(models.Model):
    company = models.ForeignKey('accounts.Company', on_delete=models.PROTECT, related_name='submissions')
    revision = models.PositiveIntegerField()
    snapshot = models.JSONField()
    submitted_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    submitted_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=12, default='pending', choices=[
        ('pending', 'Pending'), ('approved', 'Approved'), ('returned', 'Returned')])
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                                    on_delete=models.PROTECT, related_name='+')
    reviewed_at = models.DateTimeField(null=True, blank=True)
    reason = models.TextField(blank=True, max_length=2000)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['company', 'revision'], name='company_submission_revision')]


from trading.inquiry_models import Inquiry, InquiryRevision, InquiryChangeRequest  # noqa: E402,F401
from trading.quote_models import QuoteRevision, Order  # noqa: E402,F401
from trading.contract_models import OrderRevision, ContractRevision, Confirmation, CancellationRequest, OrderContractDetails, ContractPreset, ContractPresetSnapshot  # noqa: E402,F401
