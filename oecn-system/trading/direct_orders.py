"""Sales-authored orders: private draft -> contract -> customer-confirmed completion."""
from copy import deepcopy
from uuid import UUID
from django.db import transaction
from django.core.exceptions import PermissionDenied
from django.http import JsonResponse
from accounts.policies import require_company
from config.api import endpoint, payload
from events.services import record_event
from trading.models import Product
from trading.quote_models import Order
from trading.quotes import sales_actor, checked_terms
from trading.money import parse_scaled, money_total
from trading.services import invalid, check_revision, company_snapshot
from trading.contract_views import order_data

FIELDS = ('company_id','company_revision','product_id','quantity','unit','currency','unit_price','terms','requirements','request_id')


@transaction.atomic
def create_direct_order(*, actor, data):
    actor = sales_actor(actor)
    if not isinstance(data,dict) or set(data)!=set(FIELDS):
        invalid('invalid_fields')
    if type(data['company_id']) is not int or type(data['product_id']) is not int:
        invalid('invalid_fields')
    company = require_company(actor,data['company_id'])
    try:
        request_id = UUID(data['request_id'])
    except (ValueError,TypeError,AttributeError):
        invalid('invalid_fields')
    existing = Order.objects.filter(request_id=request_id).first()
    if existing:
        if existing.created_by_id != actor.pk or existing.company_id != company.pk:
            raise PermissionDenied
        return existing
    check_revision(data['company_revision'],company.revision)
    if not company.memberships.filter(user__is_active=True,user__role='customer').exists():
        invalid('direct_customer_required')
    product = Product.objects.filter(pk=data['product_id'],is_active=True).first()
    if product is None:
        invalid('product_unavailable')
    if data['unit'] not in ('kg','t'):
        invalid('unit_invalid')
    if data['currency'] not in ('USD','EUR','CNY'):
        invalid('currency_invalid')
    if not isinstance(data['requirements'],str) or not data['requirements'].strip() or len(data['requirements'])>4000:
        invalid('invalid_fields')
    quantity, price = parse_scaled(data['quantity'],3), parse_scaled(data['unit_price'],4)
    terms = checked_terms(data['terms'],publishing=True)
    certified = company_snapshot(company)
    product_data = {key:getattr(product,key) for key in ('id','model','family','name_en','name_zh','unit','revision',
        'contract_origin','contract_hs_code','contract_packing')}
    order = Order.objects.create(company=company,created_by=actor,source='direct',request_id=request_id,status='direct_draft',
        snapshot={'product':product_data,'inquiry':{'details':{'requirements':data['requirements'].strip()}},
          'buyer':{'name':company.full_registered_name or company.name,'address':company.registered_address,
                   'tel':company.phone,'company_revision':company.revision},
          'company_verification':certified,
          'quote':{'quantity_milli':quantity,'unit':data['unit'],'currency':data['currency'],
                   'unit_price_10000':price,'total_minor':money_total(quantity,price),'terms':deepcopy(terms)}})
    record_event(actor=actor,action='order.direct_created',target=f'order:{order.pk}',company=company,version=order.revision)
    return order


@endpoint('POST')
def create(request):
    order = create_direct_order(actor=request.user,data=payload(request,FIELDS,FIELDS))
    return JsonResponse(order_data(order,history=True),status=201)
