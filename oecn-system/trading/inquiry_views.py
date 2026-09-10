from django.http import JsonResponse
from django.db.models import Exists, OuterRef
from django.utils import timezone
from config.api import endpoint, payload
from trading.inquiries import (INQUIRY_FIELDS, inquiry_snapshot, inquiries_for, scoped_inquiry,
                               save_inquiry, submit_inquiry, request_change, clarify_product)
from trading.money import format_scaled
from trading.quote_models import QuoteRevision


def inquiry_data(inquiry, *, history=False):
    result = {**inquiry.details, 'id': inquiry.pk, 'company_id': inquiry.company_id,
              'company_name': inquiry.company.name, 'assigned_sales_id': inquiry.company.assigned_sales_id,
              'created_by': inquiry.created_by_id, 'status': inquiry.status, 'revision': inquiry.revision,
              'product_id': inquiry.product_id, 'product': inquiry_snapshot(inquiry)['product'],
              'quantity': format_scaled(inquiry.quantity_milli, 3) if inquiry.quantity_milli is not None else '',
              'unit': inquiry.unit, 'currency': inquiry.currency,
              'target_price': format_scaled(inquiry.target_price_10000, 4) if inquiry.target_price_10000 is not None else '',
              'budget': format_scaled(inquiry.budget_minor, 2) if inquiry.budget_minor is not None else '',
              'created_at': inquiry.created_at, 'submitted_at': inquiry.submitted_at}
    if history:
        result['revisions'] = list(inquiry.inquiryrevision_set.values(
            'id', 'revision', 'snapshot', 'kind', 'note', 'actor_id', 'created_at'))
        result['change_requests'] = list(inquiry.inquirychangerequest_set.values(
            'id', 'based_on_revision', 'note', 'actor_id', 'created_at'))
    return result


@endpoint('GET', 'POST')
def inquiries(request):
    if request.method == 'POST':
        inquiry = save_inquiry(actor=request.user, data=payload(request, INQUIRY_FIELDS))
        return JsonResponse(inquiry_data(inquiry, history=True), status=201)
    published = QuoteRevision.objects.filter(inquiry_id=OuterRef('pk'),
        inquiry_revision=OuterRef('revision'), status='published', expires_at__gt=timezone.now())
    rows = inquiries_for(request.user).annotate(has_current_quote=Exists(published))
    return JsonResponse({'inquiries': [{**inquiry_data(item), 'management_status':
        ('awaiting_confirmation' if item.has_current_quote else 'awaiting_quote')
        if item.status == 'submitted' else item.status} for item in rows]})


@endpoint('GET', 'POST')
def inquiry_detail(request, inquiry_id):
    if request.method == 'POST':
        data = payload(request, (*INQUIRY_FIELDS, 'expected_revision'), ('expected_revision',))
        inquiry = save_inquiry(actor=request.user, inquiry_id=inquiry_id,
                               expected_revision=data.pop('expected_revision'), data=data)
    else:
        inquiry = scoped_inquiry(request.user, inquiry_id)
    return JsonResponse(inquiry_data(inquiry, history=True))


@endpoint('POST')
def inquiry_submit(request, inquiry_id):
    return JsonResponse(inquiry_data(submit_inquiry(actor=request.user, inquiry_id=inquiry_id,
        **payload(request, ('expected_revision',), ('expected_revision',))), history=True))


@endpoint('POST')
def inquiry_change(request, inquiry_id):
    change = request_change(actor=request.user, inquiry_id=inquiry_id,
                             **payload(request, ('note',), ('note',)))
    return JsonResponse({'id': change.pk, 'inquiry_id': change.inquiry_id,
        'based_on_revision': change.based_on_revision, 'note': change.note, 'created_at': change.created_at})


@endpoint('POST')
def inquiry_clarify(request, inquiry_id):
    return JsonResponse(inquiry_data(clarify_product(actor=request.user, inquiry_id=inquiry_id,
        **payload(request, ('product_id', 'note', 'expected_revision'),
                  ('product_id', 'note', 'expected_revision'))), history=True))
