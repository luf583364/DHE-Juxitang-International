from django.http import HttpResponse, JsonResponse
from django.views.decorators.clickjacking import xframe_options_sameorigin
from config.api import endpoint, payload
from trading.contracts import scoped_order
from trading.contract_views import order_data
from trading.contract_generation import (details_data, save_details, prepare, render_contract, generate_contract,
                                         preset_data, save_preset, create_preset_snapshot, apply_preset_snapshot)
from trading.services import invalid


@endpoint('GET', 'POST')
def preset(request):
    if request.method == 'POST':
        return JsonResponse(save_preset(actor=request.user,
            **payload(request, ('expected_revision', 'values'), ('expected_revision', 'values'))))
    return JsonResponse(preset_data(request.user))


@endpoint('POST')
def preset_snapshot(request):
    return JsonResponse(create_preset_snapshot(actor=request.user,
        **payload(request, ('expected_revision', 'label'), ('expected_revision', 'label'))), status=201)


@endpoint('POST')
def apply_snapshot(request, order_id):
    return JsonResponse(apply_preset_snapshot(actor=request.user, order_id=order_id,
        **payload(request, ('expected_revision', 'snapshot_id'), ('expected_revision', 'snapshot_id'))))


@endpoint('GET', 'POST')
def details(request, order_id):
    if request.method == 'POST':
        order = save_details(actor=request.user, order_id=order_id,
                             **payload(request, ('expected_revision', 'values', 'changes'), ('expected_revision', 'values')))
    else:
        order = scoped_order(request.user, order_id)
    return JsonResponse(details_data(request.user, order))


@xframe_options_sameorigin
@endpoint('GET')
def preview(request, order_id):
    try:
        revision = int(request.GET.get('revision', ''))
    except (ValueError, TypeError):
        invalid('invalid_fields')
    _, context = prepare(actor=request.user, order_id=order_id, expected_revision=revision, preview=True)
    context['embedded'] = request.GET.get('embedded') == '1'
    response = HttpResponse(render_contract(context), content_type='text/html; charset=utf-8')
    response['Cache-Control'] = 'private, no-store'
    response['Content-Security-Policy'] = "frame-ancestors 'self'"
    return response


@endpoint('POST')
def generate(request, order_id):
    try:
        contract = generate_contract(actor=request.user, order_id=order_id,
            **payload(request, ('expected_revision', 'reason', 'pause_acknowledgement'), ('expected_revision',)))
    except OSError:
        return JsonResponse({'error': 'file_storage_unavailable'}, status=503)
    return JsonResponse(order_data(scoped_order(request.user, contract.order_id), history=True), status=201)
