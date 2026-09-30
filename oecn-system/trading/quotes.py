from copy import deepcopy
from datetime import datetime, timedelta
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Max
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from accounts.models import User
from accounts.policies import current_user, companies_for, require_company
from events.services import record_event
from trading.inquiry_models import Inquiry, InquiryRevision
from trading.inquiries import scoped_inquiry, responsible_recipients, inquiry_snapshot
from trading.money import parse_scaled, money_total
from trading.quote_models import QuoteRevision, Order
from trading.services import invalid, company_recipients

QUOTE_FIELDS = ('quantity', 'unit', 'currency', 'unit_price', 'terms', 'expires_at', 'expires_in_days')
TERM_FIELDS = ('trade_terms', 'payment_terms', 'transport_mode', 'delivery_time', 'destination',
               'tax_status', 'fees_note', 'fees_final')


def sales_actor(actor):
    actor = current_user(actor)
    if actor.role not in ('sales', 'admin'):
        raise PermissionDenied
    return actor


def quotes_for(actor):
    actor = current_user(actor)
    query = QuoteRevision.objects.filter(inquiry__company__in=companies_for(actor)).select_related('inquiry__company')
    return query.exclude(status='draft') if actor.role == 'customer' else query


def scoped_quote(actor, quote_id):
    if type(quote_id) is not int:
        invalid('quote_invalid')
    quote = quotes_for(actor).filter(pk=quote_id).first()
    if quote is None:
        raise PermissionDenied
    return quote


def latest_version(inquiry):
    return QuoteRevision.objects.filter(inquiry=inquiry).aggregate(value=Max('version'))['value'] or 0


def parsed_expiry(value):
    if value in (None, ''):
        return None
    if isinstance(value, str):
        try:
            value = parse_datetime(value)
        except ValueError:
            invalid('expiry_invalid')
    if not isinstance(value, datetime) or timezone.is_naive(value):
        invalid('expiry_invalid')
    return value


def checked_terms(terms, *, publishing=False):
    if not isinstance(terms, dict) or set(terms) - set(TERM_FIELDS):
        invalid('quote_terms_invalid')
    for key, value in terms.items():
        if key == 'fees_final':
            if type(value) is not bool:
                invalid('quote_terms_invalid')
        elif not isinstance(value, str) or len(value) > 2000:
            invalid('quote_terms_invalid')
    if publishing and (any(not terms.get(key, '').strip() for key in TERM_FIELDS if key != 'fees_final')
                       or terms.get('fees_final') is not True or terms.get('tax_status') not in ('included', 'excluded')):
        invalid('quote_terms_incomplete')
    return deepcopy(terms)


@transaction.atomic
def save_quote_draft(*, actor, inquiry_id, data, expected_latest_version):
    actor = sales_actor(actor)
    inquiry = scoped_inquiry(actor, inquiry_id)
    if inquiry.status != 'submitted' or Order.objects.filter(inquiry=inquiry).exists():
        invalid('inquiry_locked')
    current = latest_version(inquiry)
    if type(expected_latest_version) is not int or current != expected_latest_version:
        invalid('version_conflict')
    if not isinstance(data, dict) or set(data) - set(QUOTE_FIELDS):
        invalid('invalid_fields')
    quantity = data.get('quantity')
    price = data.get('unit_price')
    quantity = None if quantity in (None, '') else parse_scaled(quantity, 3)
    price = None if price in (None, '') else parse_scaled(price, 4)
    unit, currency = data.get('unit', inquiry.unit), data.get('currency', inquiry.currency)
    if unit not in ('kg', 't'):
        invalid('unit_invalid')
    if unit != inquiry.unit:
        invalid('unit_mismatch')
    if currency not in ('USD', 'CNY', 'EUR'):
        invalid('currency_invalid')
    revision = InquiryRevision.objects.filter(inquiry=inquiry, revision=inquiry.revision).first()
    if revision is None:
        invalid('inquiry_revision_invalid')
    days = data.get('expires_in_days')
    if days not in (None, ''):
        if type(days) is not int or not 1 <= days <= 7 or data.get('expires_at') not in (None, ''):
            invalid('expiry_invalid')
        expires_at = timezone.now() + timedelta(days=days)
    else:
        expires_at = parsed_expiry(data.get('expires_at'))
    # Freeze both submitted customer text and the offered product information.
    snapshot = inquiry_snapshot(inquiry)
    quote = QuoteRevision.objects.create(inquiry=inquiry, version=current + 1,
        inquiry_revision=inquiry.revision, quantity_milli=quantity, unit=unit, currency=currency,
        unit_price_10000=price, total_minor=money_total(quantity, price) if quantity and price else None,
        terms=checked_terms(data.get('terms', {})), expires_at=expires_at,
        product_snapshot=snapshot['product'], inquiry_snapshot=deepcopy(revision.snapshot), created_by=actor)
    record_event(actor=actor, action='quote.draft_saved', target=f'quote:{quote.pk}', company=inquiry.company,
                 version=quote.version, detail={'inquiry_id': inquiry.pk})
    return quote


def tradable_quote(quote):
    inquiry = Inquiry.objects.select_related('product', 'company').get(pk=quote.inquiry_id)
    product = inquiry.product
    if inquiry.status != 'submitted' or Order.objects.filter(inquiry=inquiry).exists():
        invalid('inquiry_locked')
    if quote.inquiry_revision != inquiry.revision:
        invalid('version_conflict')
    if product is None or not product.is_active:
        invalid('product_unavailable')
    if not quote.product_snapshot or quote.product_snapshot['id'] != product.pk:
        invalid('version_conflict')
    if quote.unit != inquiry.unit:
        invalid('unit_mismatch')
    if product.unit != quote.product_snapshot.get('unit'):
        invalid('product_unit_changed')
    if not quote.quantity_milli or not quote.unit_price_10000:
        invalid('quote_incomplete')
    if quote.expires_at is None or quote.expires_at <= timezone.now():
        invalid('quote_expired')
    if quote.currency not in ('USD', 'CNY', 'EUR') or quote.total_minor != money_total(quote.quantity_milli, quote.unit_price_10000):
        invalid('quote_invalid')
    checked_terms(quote.terms, publishing=True)
    return inquiry


@transaction.atomic
def publish_quote(*, actor, quote_id):
    actor = sales_actor(actor)
    quote = scoped_quote(actor, quote_id)
    if quote.status == 'published':
        tradable_quote(quote)
        return quote
    if quote.status != 'draft' or latest_version(quote.inquiry) != quote.version:
        invalid('version_conflict')
    inquiry = tradable_quote(quote)
    QuoteRevision.objects.filter(inquiry=inquiry, status='published').update(status='superseded')
    changed = QuoteRevision.objects.filter(pk=quote.pk, status='draft').update(status='published', published_at=timezone.now())
    if changed != 1:
        invalid('version_conflict')
    quote.refresh_from_db()
    record_event(actor=actor, action='quote.published', target=f'quote:{quote.pk}', company=inquiry.company,
                 version=quote.version, recipients=company_recipients(inquiry.company), event_key=f'quote:{quote.pk}:published')
    return quote


@transaction.atomic
def withdraw_quote(*, actor, quote_id, reason):
    actor = sales_actor(actor)
    quote = scoped_quote(actor, quote_id)
    if not isinstance(reason, str) or not reason.strip() or len(reason) > 2000:
        invalid('reason_required')
    if quote.status == 'withdrawn':
        return quote
    if quote.status != 'published' or Order.objects.filter(inquiry_id=quote.inquiry_id).exists():
        invalid('version_conflict')
    if QuoteRevision.objects.filter(pk=quote.pk, status='published').update(status='withdrawn') != 1:
        invalid('version_conflict')
    record_event(actor=actor, action='quote.withdrawn', target=f'quote:{quote.pk}', company=quote.inquiry.company,
                 version=quote.version, detail={'reason': reason.strip()}, recipients=company_recipients(quote.inquiry.company),
                 event_key=f'quote:{quote.pk}:withdrawn')
    quote.refresh_from_db()
    return quote


@transaction.atomic
def accept_quote(*, actor, quote_id):
    actor = current_user(actor)
    if actor.role != User.Role.CUSTOMER:
        raise PermissionDenied
    quote = scoped_quote(actor, quote_id)
    company = require_company(actor, quote.inquiry.company_id)
    existing = Order.objects.filter(inquiry_id=quote.inquiry_id).first()
    if existing is not None:
        if existing.accepted_quote_id == quote.pk:
            return existing
        invalid('version_conflict')
    if company.verification_status != 'approved':
        invalid('company_not_approved')
    if quote.status != 'published':
        invalid('version_conflict')
    inquiry = tradable_quote(quote)
    latest_published = QuoteRevision.objects.filter(inquiry=inquiry).exclude(status='draft').aggregate(value=Max('version'))['value']
    if latest_published != quote.version:
        invalid('version_conflict')
    if Inquiry.objects.filter(pk=inquiry.pk, status='submitted', revision=quote.inquiry_revision).update(status='ordered') != 1:
        invalid('version_conflict')
    if QuoteRevision.objects.filter(pk=quote.pk, status='published').update(status='accepted') != 1:
        invalid('version_conflict')
    order = Order.objects.create(company=company, inquiry=inquiry, accepted_quote=quote, created_by=actor,
        snapshot={'product': deepcopy(quote.product_snapshot), 'inquiry': deepcopy(quote.inquiry_snapshot),
                  'buyer': {'name': company.full_registered_name or company.name,
                            'address': company.registered_address, 'tel': company.phone, 'company_revision': company.revision},
                  'quote': {'id': quote.pk, 'version': quote.version, 'inquiry_revision': quote.inquiry_revision,
                            'quantity_milli': quote.quantity_milli, 'unit': quote.unit, 'currency': quote.currency,
                            'unit_price_10000': quote.unit_price_10000, 'total_minor': quote.total_minor,
                            'terms': deepcopy(quote.terms), 'expires_at': quote.expires_at.isoformat()}})
    recipients = list(company_recipients(company)) + list(responsible_recipients(company))
    record_event(actor=actor, action='quote.accepted', target=f'order:{order.pk}', company=company, version=1,
                 detail={'quote_id': quote.pk, 'quote_version': quote.version}, recipients=recipients,
                 event_key=f'inquiry:{inquiry.pk}:accepted')
    return order
