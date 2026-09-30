from django.http import JsonResponse
from django.db.models import F
from django.shortcuts import get_object_or_404
from accounts.policies import companies_for, current_user, require_company
from config.api import endpoint, payload
from trading.forms import COMPANY_FIELDS, PRODUCT_FIELDS
from trading.models import Product
from trading.services import (company_snapshot, create_company, save_company, submit_company, review_company, save_product, move_product)


def product_data(product, *, include_contract=False):
    return {**{field: getattr(product, field) for field in PRODUCT_FIELDS
               if field != 'technical_document' and (include_contract or not field.startswith('contract_'))},
            'id': product.pk, 'revision': product.revision, 'display_order': product.display_order,
            'technical_document': product.technical_document_id}


@endpoint('GET', 'POST', public=True)
def products(request):
    if request.method == 'POST':
        product = save_product(actor=request.user, data=payload(request, PRODUCT_FIELDS))
        return JsonResponse(product_data(product, include_contract=True), status=201)
    query = Product.objects.filter(is_active=True)
    admin = request.user.is_authenticated and current_user(request.user).role == 'admin'
    if admin:
        query = Product.objects.all()
    return JsonResponse({'products': [product_data(product, include_contract=admin)
                                      for product in query.order_by(F('display_order').asc(nulls_last=True), 'id')]})


@endpoint('GET', 'POST', public=True)
def product_detail(request, product_id):
    if request.method == 'POST':
        data = payload(request, (*PRODUCT_FIELDS, 'expected_revision'), ('expected_revision',))
        product = save_product(actor=request.user, product_id=product_id,
                               expected_revision=data.pop('expected_revision'), data=data)
        admin = True
    else:
        query = Product.objects.filter(is_active=True)
        admin = request.user.is_authenticated and current_user(request.user).role == 'admin'
        if admin:
            query = Product.objects.all()
        product = get_object_or_404(query, pk=product_id)
    return JsonResponse(product_data(product, include_contract=admin))



@endpoint('POST')
def product_move(request, product_id):
    data = payload(request, ('direction', 'neighbor_id'), ('direction', 'neighbor_id'))
    position = move_product(actor=request.user, product_id=product_id, **data)
    return JsonResponse({'id': product_id, 'display_order': position})


def submission_data(submission):
    return {'id': submission.pk, 'company_id': submission.company_id, 'revision': submission.revision,
            'snapshot': submission.snapshot, 'status': submission.status, 'reason': submission.reason,
            'submitted_at': submission.submitted_at, 'submitted_by': submission.submitted_by_id,
            'reviewed_at': submission.reviewed_at, 'reviewed_by': submission.reviewed_by_id}


def company_data(company):
    return {**company_snapshot(company), 'id': company.pk, 'revision': company.revision,
            'verification_status': company.verification_status,
            'assigned_sales_id': company.assigned_sales_id,
            'has_customers': company.memberships.filter(user__is_active=True,user__role='customer').exists(),
            'submissions': [submission_data(item) for item in company.submissions.order_by('-revision')]}


@endpoint('GET', 'POST')
def companies(request):
    if request.method == 'POST':
        return JsonResponse(company_data(create_company(actor=request.user,
            **payload(request, ('name',), ('name',)))), status=201)
    return JsonResponse({'companies': [company_data(company) for company in companies_for(request.user)]})


@endpoint('GET', 'POST')
def company_detail(request, company_id):
    if request.method == 'POST':
        data = payload(request, (*COMPANY_FIELDS, 'documents', 'expected_revision'), ('expected_revision',))
        company = save_company(actor=request.user, company_id=company_id,
                               expected_revision=data.pop('expected_revision'), data=data)
    else:
        company = require_company(request.user, company_id)
    return JsonResponse(company_data(company))


@endpoint('POST')
def company_submit(request, company_id):
    data = payload(request, ('expected_revision',), ('expected_revision',))
    submission = submit_company(actor=request.user, company_id=company_id, **data)
    return JsonResponse(submission_data(submission))


@endpoint('POST')
def company_review(request, submission_id):
    data = payload(request, ('approve', 'reason'), ('approve',))
    return JsonResponse(submission_data(review_company(actor=request.user, submission_id=submission_id, **data)))
