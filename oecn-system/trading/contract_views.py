import json
from django.http import JsonResponse
from config.api import endpoint, payload
from trading.contracts import (orders_for, scoped_order, upload_contract, confirm_contract,
                               mark_executing, cancel_order, apply_cancel, review_cancel)
from trading.services import invalid


def contract_data(contract):
    confirmation = getattr(contract, 'confirmation', None)
    return {'id': contract.pk, 'order_id': contract.order_id, 'version': contract.version,
            'order_revision': contract.order_revision.version, 'document_id': contract.document_id,
            'filename': contract.document.original_name, 'uploaded_by': contract.uploaded_by_id,
            'source': 'generated' if contract.generation_snapshot else 'uploaded',
            'contract_no': contract.generation_snapshot.get('contract_no', ''),
            'created_at': contract.created_at, 'reason': contract.reason,
            'confirmation': {'customer_id': confirmation.customer_id, 'created_at': confirmation.created_at}
                            if confirmation else None}


def cancellation_data(cancellation):
    return {'id': cancellation.pk, 'order_id': cancellation.order_id,
            'based_on_revision': cancellation.based_on_revision, 'reason': cancellation.reason,
            'state': cancellation.state, 'requested_by': cancellation.requested_by_id,
            'created_at': cancellation.created_at, 'reviewed_by': cancellation.reviewed_by_id,
            'reviewed_at': cancellation.reviewed_at, 'review_reason': cancellation.review_reason}


def exact_json(value):
    """Keep large fixed-point amounts exact across JavaScript's JSON boundary."""
    if type(value) is int and abs(value) > 9007199254740991:
        return str(value)
    if isinstance(value, dict):
        return {key: exact_json(item) for key, item in value.items()}
    if isinstance(value, list):
        return [exact_json(item) for item in value]
    return value


def order_data(order, *, history=False):
    commercial = order.commercial_revisions.order_by('-version').first()
    result = {'id': order.pk, 'inquiry_id': order.inquiry_id, 'company_id': order.company_id,
              'company_name': order.company.name, 'accepted_quote_id': order.accepted_quote_id,
              'source': order.source, 'status': order.status, 'revision': order.revision, 'created_at': order.created_at,
              'snapshot': order.snapshot, 'current_snapshot': commercial.snapshot if commercial else order.snapshot,
              'current_commercial_version': commercial.version if commercial else 0,
              'needs_contract_confirmation': order.status == 'pending_contract' and commercial is not None
                  and order.contracts.filter(order_revision=commercial, confirmation__isnull=True).exists()}
    if history:
        result['commercial_revisions'] = list(order.commercial_revisions.values(
            'id', 'version', 'snapshot', 'differences', 'reason', 'proposed_by_id', 'created_at'))
        result['contracts'] = [contract_data(contract) for contract in order.contracts.select_related(
            'document', 'order_revision', 'confirmation')]
        result['cancellation_requests'] = [cancellation_data(item) for item in order.cancellation_requests.all()]
    return exact_json(result)


@endpoint('GET')
def orders(request):
    return JsonResponse({'orders': [order_data(order) for order in orders_for(request.user)]})


@endpoint('GET')
def order_detail(request, order_id):
    return JsonResponse(order_data(scoped_order(request.user, order_id), history=True))


@endpoint('POST')
def contract_upload(request, order_id):
    fields = request.POST
    if getattr(request, 'document_upload_error', None):
        invalid(request.document_upload_error)
    if (request.content_type != 'multipart/form-data' or set(fields) - {'expected_revision', 'reason', 'changes'}
            or set(request.FILES) != {'file'} or len(request.FILES.getlist('file')) != 1
            or any(len(fields.getlist(key)) != 1 for key in fields)):
        invalid('invalid_fields')
    try:
        revision = int(fields.get('expected_revision', ''))
        changes = json.loads(fields['changes']) if 'changes' in fields else None
    except (ValueError, TypeError, RecursionError):
        invalid('invalid_fields')
    try:
        contract = upload_contract(actor=request.user, order_id=order_id, uploaded_file=request.FILES['file'],
            expected_revision=revision, changes=changes, reason=fields.get('reason', ''))
    except OSError:
        return JsonResponse({'error': 'file_storage_unavailable'}, status=503)
    return JsonResponse(order_data(scoped_order(request.user, contract.order_id), history=True), status=201)


@endpoint('POST')
def contract_confirm(request, contract_id):
    confirmation = confirm_contract(actor=request.user, contract_id=contract_id,
        **payload(request, ('expected_revision',), ('expected_revision',)))
    return JsonResponse(order_data(scoped_order(request.user, confirmation.contract.order_id), history=True))


@endpoint('POST')
def execute(request, order_id):
    order = mark_executing(actor=request.user, order_id=order_id,
        **payload(request, ('expected_revision',), ('expected_revision',)))
    return JsonResponse(order_data(order, history=True))


@endpoint('POST')
def cancel(request, order_id):
    order = cancel_order(actor=request.user, order_id=order_id,
        **payload(request, ('expected_revision', 'reason'), ('expected_revision', 'reason')))
    return JsonResponse(order_data(order, history=True))


@endpoint('POST')
def cancellation_apply(request, order_id):
    cancellation = apply_cancel(actor=request.user, order_id=order_id,
        **payload(request, ('expected_revision', 'reason'), ('expected_revision', 'reason')))
    return JsonResponse(cancellation_data(cancellation), status=201)


@endpoint('POST')
def cancellation_review(request, cancellation_id):
    cancellation = review_cancel(actor=request.user, cancellation_id=cancellation_id,
        **payload(request, ('expected_revision', 'approve', 'reason'), ('expected_revision', 'approve', 'reason')))
    return JsonResponse(cancellation_data(cancellation))
