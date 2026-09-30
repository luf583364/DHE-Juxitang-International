from copy import deepcopy
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.utils import timezone
from accounts.policies import current_user, companies_for
from documents.services import file_transaction, store_document
from documents.storage import document_path
from events.services import record_event
from trading.contract_models import OrderRevision, ContractRevision, Confirmation, CancellationRequest
from trading.quote_models import Order
from trading.quotes import sales_actor, checked_terms
from trading.inquiries import customer_actor, responsible_recipients
from trading.money import parse_scaled, money_total
from trading.services import invalid, check_revision, company_recipients

CHANGE_FIELDS = ('quantity', 'unit_price', 'unit', 'currency', 'terms')


def orders_for(actor):
    actor = current_user(actor)
    orders = Order.objects.filter(company__in=companies_for(actor)).select_related('company')
    return orders.exclude(source='direct', contracts__isnull=True) if actor.role == 'customer' else orders


def scoped_order(actor, order_id):
    if type(order_id) is not int:
        invalid('order_invalid')
    order = orders_for(actor).filter(pk=order_id).first()
    if order is None:
        raise PermissionDenied
    return order


def latest_contract(order):
    return order.contracts.select_related('document', 'order_revision').order_by('-version').first()


def require_contract_file(contract, order):
    if (contract is None or contract.document.kind != 'contract' or contract.document.company_id != order.company_id
            or contract.order_revision.order_id != order.pk):
        invalid('contract_required')
    if not document_path(contract.document.storage_name).is_file():
        invalid('document_missing')


def note_text(reason, *, required=True):
    if not isinstance(reason, str) or len(reason) > 2000 or (required and not reason.strip()):
        invalid('reason_required')
    return reason.strip()


def transition(order, status):
    order.status, order.revision = status, order.revision + 1
    order.save(update_fields=['status', 'revision'])


def changed_snapshot(before, changes):
    if not isinstance(changes, dict) or set(changes) - set(CHANGE_FIELDS):
        invalid('order_changes_invalid')
    snapshot = deepcopy(before)
    quote = snapshot['quote']
    for field, stored, places in [('quantity', 'quantity_milli', 3), ('unit_price', 'unit_price_10000', 4)]:
        if field in changes:
            quote[stored] = parse_scaled(changes[field], places)
    if 'unit' in changes and changes['unit'] != quote['unit']:
        invalid('unit_mismatch')
    if 'currency' in changes:
        if changes['currency'] not in ('USD', 'CNY', 'EUR'):
            invalid('currency_invalid')
        if changes['currency'] != quote['currency'] and 'unit_price' not in changes:
            invalid('explicit_price_required')
        quote['currency'] = changes['currency']
    if 'terms' in changes:
        if not isinstance(changes['terms'], dict):
            invalid('quote_terms_invalid')
        quote['terms'] = checked_terms({**quote['terms'], **changes['terms']}, publishing=True)
    quote['total_minor'] = money_total(quote['quantity_milli'], quote['unit_price_10000'])
    differences = {key: {'before': before['quote'].get(key), 'after': value}
                   for key, value in quote.items() if before['quote'].get(key) != value}
    return snapshot, differences


def upload_contract(*, actor, order_id, uploaded_file, expected_revision, changes=None, reason='', generation_snapshot=None):
    with file_transaction():
        actor = sales_actor(actor)
        order = scoped_order(actor, order_id)
        check_revision(expected_revision, order.revision)
        if order.status not in ('direct_draft', 'pending_contract', 'pending_sales_review', 'executing'):
            invalid('order_locked')
        if order.status == 'executing' and changes is None:
            invalid('pause_acknowledgement_required')
        if order.source == 'direct' and order.company.verification_status != 'approved':
            invalid('company_not_approved')
        previous = latest_contract(order)
        reason = note_text(reason, required=previous is not None or bool(changes))
        old_revision = order.commercial_revisions.order_by('-version').first()
        before = old_revision.snapshot if old_revision else order.snapshot
        snapshot, differences = changed_snapshot(before, {} if changes is None else changes)
        document = store_document(actor=actor, company_id=order.company_id, kind='contract', uploaded_file=uploaded_file)
        commercial = OrderRevision.objects.create(order=order, version=old_revision.version + 1 if old_revision else 1,
            snapshot=snapshot, differences=differences, reason=reason, proposed_by=actor)
        contract = ContractRevision.objects.create(order=order, version=previous.version + 1 if previous else 1,
            order_revision=commercial, document=document, uploaded_by=actor, reason=reason,
            generation_snapshot=deepcopy(generation_snapshot or {}))
        prior_status = order.status
        transition(order, 'pending_contract')
        record_event(actor=actor, action='contract.uploaded', target=f'contract:{contract.pk}', company=order.company,
            version=contract.version, detail={'order_id': order.pk, 'order_revision': commercial.version,
            'changed_fields': sorted(differences), 'previous_status': prior_status, 'reason': reason},
            recipients=company_recipients(order.company))
        return contract


@transaction.atomic
def confirm_contract(*, actor, contract_id, expected_revision):
    actor = customer_actor(actor)
    if type(contract_id) is not int:
        invalid('contract_invalid')
    contract = ContractRevision.objects.select_related('document', 'order_revision').filter(pk=contract_id).first()
    if contract is None:
        raise PermissionDenied
    order = scoped_order(actor, contract.order_id)
    check_revision(expected_revision, order.revision)
    current = latest_contract(order)
    if current is None or current.pk != contract.pk:
        invalid('version_conflict')
    require_contract_file(contract, order)
    existing = Confirmation.objects.filter(contract=contract).first()
    if existing and order.status in ('pending_sales_review', 'executing', 'completed'):
        return existing
    if order.status != 'pending_contract':
        invalid('order_locked')
    confirmation = Confirmation.objects.create(contract=contract, customer=actor)
    transition(order, 'completed' if order.source == 'direct' else 'pending_sales_review')
    record_event(actor=actor, action='contract.confirmed', target=f'contract:{contract.pk}', company=order.company,
        version=contract.version, detail={'order_id': order.pk, 'order_revision': contract.order_revision.version},
        recipients=responsible_recipients(order.company), event_key=f'contract:{contract.pk}:confirmed')
    return confirmation


@transaction.atomic
def mark_executing(*, actor, order_id, expected_revision):
    actor = sales_actor(actor)
    order = scoped_order(actor, order_id)
    check_revision(expected_revision, order.revision)
    contract = latest_contract(order)
    require_contract_file(contract, order)
    if not Confirmation.objects.filter(contract=contract).exists():
        invalid('confirmation_required')
    if order.status == 'executing':
        return order
    if order.status != 'pending_sales_review':
        invalid('order_locked')
    transition(order, 'executing')
    record_event(actor=actor, action='order.executing', target=f'order:{order.pk}', company=order.company,
        version=order.revision, detail={'contract_id': contract.pk, 'contract_version': contract.version},
        recipients=company_recipients(order.company), event_key=f'contract:{contract.pk}:executing')
    return order


@transaction.atomic
def cancel_order(*, actor, order_id, expected_revision, reason):
    actor = current_user(actor)
    order = scoped_order(actor, order_id)
    check_revision(expected_revision, order.revision)
    reason = note_text(reason)
    if order.status == 'cancelled':
        return order
    if order.status not in ('direct_draft', 'pending_contract', 'pending_sales_review'):
        invalid('cancellation_request_required')
    transition(order, 'cancelled')
    record_event(actor=actor, action='order.cancelled', target=f'order:{order.pk}', company=order.company,
        version=order.revision, detail={'reason': reason},
        recipients=(list(company_recipients(order.company)) if order.source != 'direct' or order.contracts.exists() else []) + list(responsible_recipients(order.company)),
        event_key=f'order:{order.pk}:cancelled')
    return order


@transaction.atomic
def apply_cancel(*, actor, order_id, expected_revision, reason):
    actor = customer_actor(actor)
    order = scoped_order(actor, order_id)
    check_revision(expected_revision, order.revision)
    reason = note_text(reason)
    if order.status == 'cancel_pending':
        invalid('cancellation_pending')
    if order.status != 'executing':
        invalid('order_not_executing')
    cancellation = CancellationRequest.objects.create(order=order, based_on_revision=order.revision,
                                                      reason=reason, requested_by=actor)
    transition(order, 'cancel_pending')
    record_event(actor=actor, action='order.cancellation_requested', target=f'cancellation:{cancellation.pk}',
        company=order.company, version=order.revision, detail={'order_id': order.pk},
        recipients=responsible_recipients(order.company))
    return cancellation


@transaction.atomic
def review_cancel(*, actor, cancellation_id, expected_revision, approve, reason):
    actor = sales_actor(actor)
    if type(cancellation_id) is not int or type(approve) is not bool:
        invalid('cancellation_invalid')
    cancellation = CancellationRequest.objects.filter(pk=cancellation_id).first()
    if cancellation is None:
        raise PermissionDenied
    order = scoped_order(actor, cancellation.order_id)
    check_revision(expected_revision, order.revision)
    reason = note_text(reason)
    if (order.status != 'cancel_pending' or cancellation.state != 'pending'
            or order.revision != cancellation.based_on_revision + 1):
        invalid('version_conflict')
    cancellation.state = 'approved' if approve else 'rejected'
    cancellation.reviewed_by, cancellation.reviewed_at, cancellation.review_reason = actor, timezone.now(), reason
    cancellation.save(update_fields=['state', 'reviewed_by', 'reviewed_at', 'review_reason'])
    transition(order, 'cancelled' if approve else 'executing')
    record_event(actor=actor, action='order.cancellation_' + cancellation.state,
        target=f'cancellation:{cancellation.pk}', company=order.company, version=order.revision,
        detail={'order_id': order.pk, 'reason': reason}, recipients=company_recipients(order.company))
    return cancellation
