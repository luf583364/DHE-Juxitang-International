from django import forms
from accounts.models import Company
from trading.models import Product

COMPANY_FIELDS = ('name', 'full_registered_name', 'immediate_parent', 'ultimate_parent',
                  'registered_address', 'head_office_address', 'phone', 'fax', 'country',
                  'registration_number', 'ownership_status', 'exchange_symbol', 'website')
REQUIRED_COMPANY_FIELDS = ('name', 'full_registered_name', 'country', 'registration_number',
                           'registered_address', 'head_office_address', 'phone')
KEY_COMPANY_FIELDS = ('name', 'full_registered_name', 'country', 'registration_number', 'registered_address')
DOCUMENT_KINDS = ('license', 'registration', 'charter', 'owners', 'bank', 'other')
REQUIRED_DOCUMENTS = ('license', 'registration')
PRODUCT_FIELDS = ('model', 'family', 'name_en', 'name_zh', 'description_en', 'description_zh',
                  'unit', 'is_active', 'technical_document', 'contract_origin', 'contract_hs_code',
                  'contract_packing')


class CompanyForm(forms.ModelForm):
    class Meta:
        model = Company
        fields = COMPANY_FIELDS


class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = PRODUCT_FIELDS
