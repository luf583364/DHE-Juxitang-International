from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import F, Max
from django.utils import timezone
from accounts.models import Company, User
from accounts.policies import current_user, require_admin, require_company
from trading.forms import (CompanyForm, ProductForm, COMPANY_FIELDS, KEY_COMPANY_FIELDS,
                           REQUIRED_COMPANY_FIELDS, DOCUMENT_KINDS, REQUIRED_DOCUMENTS, PRODUCT_FIELDS)
from trading.models import CompanySubmission, Product


def invalid(code):
    raise ValidationError(code, code=code)


def company_snapshot(company):
    return {**{field: getattr(company, field) for field in COMPANY_FIELDS}, 'documents': dict(company.documents)}


def company_recipients(company):
    return User.objects.filter(is_active=True).filter(membership__company=company)


@transaction.atomic
def create_company(*, actor, name):
    from events.services import record_event
    actor = require_admin(actor)
    if not isinstance(name, str) or not name.strip() or len(name.strip()) > 200:
        invalid('company_name_invalid')
    company = Company.objects.create(name=name.strip())
    record_event(actor=actor, action='company.created', target=f'company:{company.pk}', company=company)
    return company


def check_revision(value, current):
    if type(value) is not int or value != current:
        invalid('version_conflict')


def validate_documents(company, documents, *, required=False):
    from documents.models import StoredDocument
    from documents.storage import document_path
    if not isinstance(documents, dict) or set(documents) - set(DOCUMENT_KINDS):
        invalid('documents_invalid')
    if required and any(kind not in documents for kind in REQUIRED_DOCUMENTS):
        invalid('documents_required')
    for kind, value in documents.items():
        ids = value if isinstance(value,list) else [value]
        if not 1 <= len(ids) <= 5 or any(type(item) is not int for item in ids) or len(set(ids)) != len(ids):
            invalid('documents_invalid')
        for document_id in ids:
            document = StoredDocument.objects.filter(pk=document_id, company=company, kind=kind).first()
            if document is None:
                invalid('documents_invalid')
            if not document_path(document.storage_name).is_file():
                invalid('document_missing')



@transaction.atomic
def save_company(*, actor, company_id, data, expected_revision):
    from events.services import record_event
    actor = current_user(actor)
    company = require_company(actor, company_id)
    if actor.role == User.Role.SALES:
        raise PermissionDenied
    check_revision(expected_revision, company.revision)
    if not isinstance(data, dict) or set(data) - set(COMPANY_FIELDS) - {'documents'}:
        invalid('invalid_fields')
    if any(not isinstance(value, str) for key, value in data.items() if key in COMPANY_FIELDS):
        invalid('invalid_fields')
    before = company_snapshot(company)
    form = CompanyForm({**before, **data}, instance=company)
    if not form.is_valid():
        raise ValidationError(form.errors.as_data())
    documents = data.get('documents', company.documents)
    validate_documents(company, documents)
    company = form.save(commit=False)
    company.documents = dict(documents)
    after = company_snapshot(company)
    changed = [field for field in after if before[field] != after[field]]
    if not changed:
        return company
    key_changed = any(field in changed for field in KEY_COMPANY_FIELDS) or any(
        before['documents'].get(kind) != documents.get(kind) for kind in REQUIRED_DOCUMENTS)
    if key_changed or company.verification_status in ('pending', 'returned'):
        company.verification_status = 'draft'
    company.revision += 1
    company.save()
    record_event(actor=actor, action='company.updated', target=f'company:{company.pk}', company=company,
                 version=company.revision, detail={'changed_fields': changed,
                 'verification_status': company.verification_status}, recipients=company_recipients(company))
    return company


@transaction.atomic
def submit_company(*, actor, company_id, expected_revision):
    from events.services import record_event
    actor = current_user(actor)
    company = require_company(actor, company_id)
    if actor.role == User.Role.SALES:
        raise PermissionDenied
    check_revision(expected_revision, company.revision)
    if company.verification_status == 'pending':
        return company.submissions.get(revision=company.revision)
    if company.verification_status == 'approved':
        invalid('already_approved')
    if any(not getattr(company, field).strip() for field in REQUIRED_COMPANY_FIELDS):
        invalid('company_fields_required')
    validate_documents(company, company.documents, required=True)
    # A returned submission can be resubmitted unchanged, but receives a new immutable version.
    company.revision += 1
    company.verification_status = 'pending'
    company.save(update_fields=['revision', 'verification_status'])
    submission = CompanySubmission.objects.create(company=company, revision=company.revision,
        snapshot=company_snapshot(company), submitted_by=actor)
    record_event(actor=actor, action='company.submitted', target=f'company_submission:{submission.pk}', company=company,
                 version=company.revision, recipients=User.objects.filter(role='admin', is_active=True))
    return submission


@transaction.atomic
def review_company(*, actor, submission_id, approve, reason=''):
    from events.services import record_event
    actor = require_admin(actor)
    if type(approve) is not bool or not isinstance(reason, str) or len(reason) > 2000:
        invalid('review_invalid')
    if not approve and not reason.strip():
        invalid('reason_required')
    submission = CompanySubmission.objects.select_related('company').filter(pk=submission_id).first()
    if submission is None:
        invalid('submission_invalid')
    company = submission.company
    if (submission.status != 'pending' or company.verification_status != 'pending'
            or company.revision != submission.revision or company_snapshot(company) != submission.snapshot):
        invalid('version_conflict')
    validate_documents(company, company.documents, required=True)
    submission.status = 'approved' if approve else 'returned'
    submission.reviewed_by, submission.reviewed_at, submission.reason = actor, timezone.now(), reason.strip()
    submission.save(update_fields=['status', 'reviewed_by', 'reviewed_at', 'reason'])
    company.verification_status = submission.status
    company.save(update_fields=['verification_status'])
    record_event(actor=actor, action='company.' + submission.status, target=f'company_submission:{submission.pk}', company=company,
                 version=submission.revision, detail={'reason': reason.strip()},
                 recipients=company_recipients(company))
    return submission


@transaction.atomic
def save_product(*, actor, data, product_id=None, expected_revision=None):
    from documents.storage import document_path
    from events.services import record_event
    actor = require_admin(actor)
    if not isinstance(data, dict) or set(data) - set(PRODUCT_FIELDS):
        invalid('invalid_fields')
    product = Product.objects.filter(pk=product_id).first() if product_id else None
    if product_id and product is None:
        invalid('product_invalid')
    if product is not None:
        check_revision(expected_revision, product.revision)
    before = {field: getattr(product, field) for field in PRODUCT_FIELDS if field != 'technical_document'} if product else {}
    if product:
        before['technical_document'] = product.technical_document_id
    if any(not isinstance(value, str) for key, value in data.items()
           if key not in ('is_active', 'technical_document')):
        invalid('invalid_fields')
    if 'is_active' in data and type(data['is_active']) is not bool:
        invalid('invalid_fields')
    if data.get('technical_document') is not None and type(data['technical_document']) is not int:
        invalid('documents_invalid')
    form = ProductForm({**before, **data}, instance=product)
    if not form.is_valid():
        raise ValidationError(form.errors.as_data())
    document = form.cleaned_data['technical_document']
    if document and (document.kind != 'product' or document.company_id is not None):
        invalid('documents_invalid')
    if document and not document_path(document.storage_name).is_file():
        invalid('document_missing')
    product = form.save(commit=False)
    if product.pk:
        product.revision += 1
    else:
        product.display_order = (Product.objects.aggregate(last=Max('display_order'))['last'] or 0) + 1
    product.save()
    record_event(actor=actor, action='product.saved', target=f'product:{product.pk}', version=product.revision,
                 detail={'model': product.model, 'is_active': product.is_active})
    return product


@transaction.atomic
def move_product(*, actor, product_id, direction, neighbor_id):
    from events.services import record_event
    actor = require_admin(actor)
    if direction not in ('up', 'down') or type(neighbor_id) is not int:
        invalid('invalid_fields')
    products = list(Product.objects.select_for_update().order_by(F('display_order').asc(nulls_last=True), 'pk'))
    index = next((i for i, item in enumerate(products) if item.pk == product_id), None)
    if index is None:
        invalid('product_invalid')
    adjacent = index + (-1 if direction == 'up' else 1)
    if adjacent < 0 or adjacent >= len(products):
        invalid('invalid_fields')
    product, neighbor = products[index], products[adjacent]
    if neighbor.pk != neighbor_id:
        invalid('version_conflict')
    for position, item in enumerate(products, start=1):
        if item.display_order != position:
            Product.objects.filter(pk=item.pk).update(display_order=position)
    Product.objects.filter(pk=product.pk).update(display_order=adjacent + 1)
    Product.objects.filter(pk=neighbor.pk).update(display_order=index + 1)
    record_event(actor=actor, action='product.moved', target=f'product:{product.pk}',
                 detail={'model': product.model, 'direction': direction,
                         'from_position': index + 1, 'to_position': adjacent + 1})
    return adjacent + 1
