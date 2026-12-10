from copy import deepcopy
from datetime import date
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from accounts.models import User
from accounts.policies import companies_for, current_user
from events.services import record_event
from trading.models import Inquiry, InquiryRevision, InquiryChangeRequest, Product
from trading.money import parse_scaled
from trading.services import check_revision, invalid

DETAIL_FIELDS = ('requirements', 'trade_terms', 'transport_mode', 'destination', 'delivery_date', 'payment_terms')
INQUIRY_FIELDS = ('product_id', 'quantity', 'unit', 'currency', 'target_price', 'budget', *DETAIL_FIELDS)


def inquiries_for(actor):
    return Inquiry.objects.filter(company__in=companies_for(actor)).select_related('company', 'product')


def scoped_inquiry(actor, inquiry_id):
    if type(inquiry_id) is not int:
        invalid('inquiry_invalid')
    inquiry = inquiries_for(actor).filter(pk=inquiry_id).first()
    if inquiry is None:
        raise PermissionDenied
    return inquiry


def customer_actor(actor):
    actor = current_user(actor)
    if actor.role != User.Role.CUSTOMER:
        raise PermissionDenied
    return actor


def responsible_recipients(company):
    sales = User.objects.filter(pk=company.assigned_sales_id, role=User.Role.SALES, is_active=True)
    if sales.exists():
        return sales
    return User.objects.filter(role=User.Role.ADMIN, is_active=True)


def submission_recipients(company):
    return User.objects.filter(Q(role=User.Role.ADMIN) | Q(pk=company.assigned_sales_id), is_active=True)


def inquiry_snapshot(inquiry):
    product = inquiry.product
    return {
        'product': ({'id': product.pk, 'model': product.model, 'family': product.family,
                     'name_en': product.name_en, 'name_zh': product.name_zh, 'unit': product.unit,
                     'description_en': product.description_en, 'description_zh': product.description_zh,
                     'contract_origin': product.contract_origin, 'contract_hs_code': product.contract_hs_code,
                     'contract_packing': product.contract_packing,
                     'revision': product.revision, 'technical_document_id': product.technical_document_id}
                    if product else None),
        'quantity_milli': inquiry.quantity_milli, 'unit': inquiry.unit, 'currency': inquiry.currency,
        'target_price_10000': inquiry.target_price_10000, 'budget_minor': inquiry.budget_minor,
        'details': deepcopy(inquiry.details),
    }


def active_product(product_id):
    if type(product_id) is not int:
        invalid('product_invalid')
    product = Product.objects.filter(pk=product_id, is_active=True).first()
    if product is None:
        invalid('product_unavailable')
    return product


@transaction.atomic
def save_inquiry(*, actor, data, inquiry_id=None, expected_revision=None):
    actor = customer_actor(actor)
    if not isinstance(data, dict) or set(data) - set(INQUIRY_FIELDS):
        invalid('invalid_fields')
    if inquiry_id is None:
        company = companies_for(actor).first()
        if company is None:
            raise PermissionDenied
        inquiry = Inquiry(company=company, created_by=actor)
    else:
        inquiry = scoped_inquiry(actor, inquiry_id)
        check_revision(expected_revision, inquiry.revision)
        if inquiry.status != 'draft':
            invalid('inquiry_locked')
    if 'product_id' in data:
        inquiry.product = active_product(data['product_id']) if data['product_id'] is not None else None
    for input_field, model_field, places in [('quantity', 'quantity_milli', 3),
                                            ('target_price', 'target_price_10000', 4), ('budget', 'budget_minor', 2)]:
        if input_field in data:
            value = data[input_field]
            setattr(inquiry, model_field, None if value is None or value == '' else parse_scaled(value, places))
    if 'currency' in data:
        if data['currency'] not in ('USD', 'CNY', 'EUR'):
            invalid('currency_invalid')
        inquiry.currency = data['currency']
    if 'unit' in data:
        if data['unit'] not in ('kg', 't'):
            invalid('unit_invalid')
        inquiry.unit = data['unit']
    for field in DETAIL_FIELDS:
        if field in data:
            value = data[field]
            if not isinstance(value, str) or len(value) > (4000 if field == 'requirements' else 500):
                invalid('inquiry_detail_invalid')
            if field == 'delivery_date' and value:
                try:
                    if date.fromisoformat(value).isoformat() != value:
                        raise ValueError
                except ValueError:
                    invalid('delivery_date_invalid')
            inquiry.details[field] = value.strip()
    if inquiry.pk:
        inquiry.revision += 1
    inquiry.save()
    record_event(actor=actor, action='inquiry.draft_saved', target=f'inquiry:{inquiry.pk}',
                 company=inquiry.company, version=inquiry.revision, detail={'fields': sorted(data)})
    return inquiry


@transaction.atomic
def submit_inquiry(*, actor, inquiry_id, expected_revision):
    actor = customer_actor(actor)
    inquiry = scoped_inquiry(actor, inquiry_id)
    check_revision(expected_revision, inquiry.revision)
    if inquiry.status == 'submitted':
        return inquiry
    if inquiry.status != 'draft':
        invalid('inquiry_locked')
    if not inquiry.quantity_milli or any(not inquiry.details.get(field) for field in DETAIL_FIELDS):
        invalid('inquiry_fields_required')
    if inquiry.product_id:
        active_product(inquiry.product_id)
    if date.fromisoformat(inquiry.details['delivery_date']) < timezone.localdate():
        invalid('delivery_date_past')
    inquiry.status, inquiry.submitted_at = 'submitted', timezone.now()
    inquiry.save(update_fields=['status', 'submitted_at', 'updated_at'])
    InquiryRevision.objects.create(inquiry=inquiry, revision=inquiry.revision, actor=actor,
                                   kind='submitted', snapshot=inquiry_snapshot(inquiry))
    record_event(actor=actor, action='inquiry.submitted', target=f'inquiry:{inquiry.pk}', company=inquiry.company,
                 version=inquiry.revision, recipients=submission_recipients(inquiry.company))
    return inquiry


def valid_note(note):
    if not isinstance(note, str) or not note.strip() or len(note) > 4000:
        invalid('note_required')
    return note.strip()


@transaction.atomic
def request_change(*, actor, inquiry_id, note):
    actor = customer_actor(actor)
    inquiry = scoped_inquiry(actor, inquiry_id)
    if inquiry.status != 'submitted':
        invalid('inquiry_locked')
    note = valid_note(note)
    previous = InquiryChangeRequest.objects.filter(inquiry=inquiry, actor=actor).last()
    if previous and previous.based_on_revision == inquiry.revision and previous.note == note:
        return previous
    change = InquiryChangeRequest.objects.create(inquiry=inquiry, actor=actor,
        based_on_revision=inquiry.revision, note=note)
    record_event(actor=actor, action='inquiry.change_requested', target=f'inquiry_change:{change.pk}',
                 company=inquiry.company, version=inquiry.revision,
                 recipients=responsible_recipients(inquiry.company))
    return change


@transaction.atomic
def clarify_product(*, actor, inquiry_id, product_id, note, expected_revision):
    actor = current_user(actor)
    if actor.role not in (User.Role.SALES, User.Role.ADMIN):
        raise PermissionDenied
    inquiry = scoped_inquiry(actor, inquiry_id)
    check_revision(expected_revision, inquiry.revision)
    if inquiry.status != 'submitted':
        invalid('inquiry_locked')
    note = valid_note(note)
    product = active_product(product_id)
    if inquiry.product_id == product.pk:
        invalid('product_unchanged')
    inquiry.product, inquiry.revision = product, inquiry.revision + 1
    inquiry.save(update_fields=['product', 'revision', 'updated_at'])
    InquiryRevision.objects.create(inquiry=inquiry, revision=inquiry.revision, actor=actor,
        kind='product_clarified', note=note, snapshot=inquiry_snapshot(inquiry))
    record_event(actor=actor, action='inquiry.product_clarified', target=f'inquiry:{inquiry.pk}',
        company=inquiry.company, version=inquiry.revision, detail={'product_id': product.pk},
        recipients=User.objects.filter(membership__company=inquiry.company, is_active=True))
    return inquiry
