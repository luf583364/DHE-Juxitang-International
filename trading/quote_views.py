from django.http import JsonResponse
from config.api import endpoint, payload
from trading.money import format_scaled
from trading.quotes import (QUOTE_FIELDS, quotes_for, scoped_quote, save_quote_draft,
                            publish_quote, withdraw_quote, accept_quote)
from trading.inquiries import scoped_inquiry


def quote_json(quote):
    return {'id': quote.pk, 'inquiry_id': quote.inquiry_id, 'version': quote.version,
            'inquiry_revision': quote.inquiry_revision, 'status': quote.status,
            'quantity': format_scaled(quote.quantity_milli, 3) if quote.quantity_milli else None,
            'unit': quote.unit, 'currency': quote.currency,
            'unit_price': format_scaled(quote.unit_price_10000, 4) if quote.unit_price_10000 else None,
            'total': format_scaled(quote.total_minor, 2) if quote.total_minor is not None else None,
            'terms': quote.terms, 'expires_at': quote.expires_at.isoformat() if quote.expires_at else None,
            'product': quote.product_snapshot, 'inquiry_snapshot': quote.inquiry_snapshot,
            'created_at': quote.created_at.isoformat(),
            'published_at': quote.published_at.isoformat() if quote.published_at else None}


@endpoint('GET', 'POST')
def inquiry_quotes(request, inquiry_id):
    if request.method == 'GET':
        scoped_inquiry(request.user, inquiry_id)
        return JsonResponse({'quotes': [quote_json(quote) for quote in quotes_for(request.user).filter(inquiry_id=inquiry_id)]})
    data = payload(request, (*QUOTE_FIELDS, 'expected_latest_version'), required=('expected_latest_version',))
    version = data.pop('expected_latest_version')
    quote = save_quote_draft(actor=request.user, inquiry_id=inquiry_id, data=data, expected_latest_version=version)
    return JsonResponse(quote_json(quote), status=201)


@endpoint('GET')
def detail(request, quote_id):
    return JsonResponse(quote_json(scoped_quote(request.user, quote_id)))


@endpoint('POST')
def publish(request, quote_id):
    payload(request, ())
    return JsonResponse(quote_json(publish_quote(actor=request.user, quote_id=quote_id)))


@endpoint('POST')
def withdraw(request, quote_id):
    data = payload(request, ('reason',), required=('reason',))
    return JsonResponse(quote_json(withdraw_quote(actor=request.user, quote_id=quote_id, reason=data['reason'])))


@endpoint('POST')
def accept(request, quote_id):
    payload(request, ())
    order = accept_quote(actor=request.user, quote_id=quote_id)
    return JsonResponse({'order_id': order.pk, 'status': order.status, 'revision': order.revision})
