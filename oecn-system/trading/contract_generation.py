"""Order-driven XJP drafts; sales amendments publish only with a new contract version."""
from copy import deepcopy
from datetime import date
from hashlib import sha256
import subprocess
import sys

from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.validators import validate_email
from django.db import transaction
from django.template.loader import render_to_string
from django.utils import timezone

from accounts.policies import current_user, require_admin
from documents.services import file_transaction
from events.services import record_event
from trading.contract_models import ContractPreset, ContractPresetSnapshot, OrderContractDetails
from trading.contract_clauses import CLAUSE_FIELDS, CLAUSE_SECTIONS, DEFAULT_CLAUSES
from trading.contracts import scoped_order, latest_contract, upload_contract, note_text, changed_snapshot
from trading.money import format_scaled, money_total
from trading.quotes import sales_actor
from trading.services import check_revision, invalid
from trading.models import Product

TEMPLATE_VERSION = 'xjp-2026-09-29-editable-clauses'
# name, English label, Chinese label, group, required, input type
FIELDS = [
    ('buyer_name', 'Buyer legal name', '买方合同主体全称', 'buyer', True, 'text'),
    ('buyer_address', 'Buyer address', '买方注册地址', 'buyer', True, 'textarea'),
    ('buyer_tel', 'Buyer telephone', '买方联系电话', 'buyer', True, 'text'),
    ('seller_name', 'Seller legal name', '卖方合同主体全称', 'seller', True, 'text'),
    ('seller_address', 'Seller address', '卖方地址', 'seller', True, 'textarea'),
    ('seller_tel', 'Seller telephone', '卖方电话', 'seller', True, 'text'),
    ('seller_fax', 'Seller fax (optional)', '卖方传真（选填）', 'seller', False, 'text'),
    ('origin', 'Country of origin', '原产国', 'shipment', True, 'text'),
    ('hs_code', 'H.S. code', '商品海关编码（按实际产品核对）', 'shipment', True, 'text'),
    ('packing', 'Packing', '包装方式', 'shipment', True, 'textarea'),
    ('load_port', 'Port of loading', '装货港', 'shipment', True, 'text'),
    ('discharge_port', 'Port of discharge', '卸货港（核对订单目的地）', 'shipment', True, 'text'),
    ('latest_shipment', 'Latest shipment date', '最迟装运日期', 'shipment', True, 'date'),
    ('advance_date', 'LC / TT receipt deadline', '信用证／电汇到账截止日期', 'shipment', True, 'date'),
    ('bank_name', 'Beneficiary bank', '收款银行名称', 'bank', True, 'text'),
    ('bank_swift', 'Bank SWIFT code', '收款银行 SWIFT', 'bank', True, 'text'),
    ('bank_address', 'Bank address', '收款银行地址', 'bank', True, 'textarea'),
    ('bank_account', 'Beneficiary account number', '卖方收款账号', 'bank', True, 'text'),
    ('corrs_bank', 'Correspondent bank (optional)', '中转银行（选填）', 'bank', False, 'text'),
    ('bank_swift2', 'Correspondent SWIFT (optional)', '中转银行 SWIFT（选填）', 'bank', False, 'text'),
    ('trader1_name', 'Sales contact', '销售联系人', 'contacts', True, 'text'),
    ('trader1_email', 'Sales email', '销售联系邮箱', 'contacts', True, 'email'),
    ('trader1_mobile', 'Sales mobile (optional)', '销售手机（选填）', 'contacts', False, 'text'),
    ('trader2_name', 'Second sales contact (optional)', '第二销售联系人（选填）', 'contacts', False, 'text'),
    ('trader2_email', 'Second sales email (optional)', '第二销售邮箱（选填）', 'contacts', False, 'email'),
    ('trader2_mobile', 'Second sales mobile (optional)', '第二销售手机（选填）', 'contacts', False, 'text'),
    ('operations_name', 'Operations contact', '运营联系人', 'contacts', True, 'text'),
    ('operations_email', 'Operations email', '运营联系邮箱', 'contacts', True, 'email'),
    ('operations_mobile', 'Operations mobile (optional)', '运营手机（选填）', 'contacts', False, 'text'),
]
FIELDS += [(key, en, zh, 'clauses', True, 'textarea') for key, en, zh, _ in CLAUSE_FIELDS]
BUYER_FIELDS = {row[0] for row in FIELDS if row[3] == 'buyer'}
PRESET_FIELDS = {key for key, _, _, group, _, _ in FIELDS
                 if group in ('seller', 'bank') or key in ('load_port', 'trader1_name',
                 'trader1_email', 'trader1_mobile', 'operations_name', 'operations_email', 'operations_mobile')}
EDITABLE_STATES = {'direct_draft', 'pending_contract', 'pending_sales_review', 'executing'}


def current_snapshot(order):
    commercial = order.commercial_revisions.order_by('-version').first()
    return deepcopy(commercial.snapshot if commercial else order.snapshot)


def commercial_version(order):
    latest = order.commercial_revisions.order_by('-version').first()
    return latest.version if latest else 0


def draft_snapshot(order):
    saved = OrderContractDetails.objects.filter(order=order).first()
    changes = saved.proposed_changes if saved else {}
    if changes and saved.based_on_commercial_version != commercial_version(order):
        invalid('contract_draft_stale')
    snapshot, differences = changed_snapshot(current_snapshot(order), changes)
    return snapshot, differences, changes


def initial_details(order):
    company = order.company
    preset = ContractPreset.objects.filter(pk=1).values_list('values', flat=True).first() or {}
    snapshot = current_snapshot(order)
    product_snapshot = snapshot.get('product') or {}
    product = Product.objects.filter(pk=product_snapshot.get('id')).first()
    buyer = None if order.source=='direct' and order.status=='direct_draft' else order.snapshot.get('buyer')
    if buyer is None:
        approved = company.submissions.filter(status='approved').order_by('-revision').first()
        certified = approved.snapshot if approved else {}
        buyer = {
            'name':certified.get('full_registered_name') or certified.get('name') or company.full_registered_name or company.name,
            'address':certified.get('registered_address',company.registered_address),
            'tel':certified.get('phone',company.phone),
        }
    sales = company.assigned_sales or (order.accepted_quote.created_by if order.accepted_quote_id else order.created_by)
    return {
        **{key: preset[key] for key in PRESET_FIELDS if preset.get(key)},
        'origin': product_snapshot.get('contract_origin') or (product.contract_origin if product else ''),
        'hs_code': product_snapshot.get('contract_hs_code') or (product.contract_hs_code if product else ''),
        'packing': product_snapshot.get('contract_packing') or (product.contract_packing if product else ''),
        'buyer_name': buyer.get('name', company.full_registered_name or company.name),
        'buyer_address': buyer.get('address', company.registered_address),
        'buyer_tel': buyer.get('tel', company.phone),
        'discharge_port': snapshot['quote']['terms'].get('destination', ''),
        'trader1_name': ((sales.full_name or sales.get_full_name()) if sales else '') or preset.get('trader1_name', ''),
        'trader1_email': (sales.email if sales else '') or preset.get('trader1_email', ''),
        'trader1_mobile': (sales.mobile if sales else '') or preset.get('trader1_mobile', ''),
    }


def details_values(order):
    saved = OrderContractDetails.objects.filter(order=order).first()
    values = {row[0]: '' for row in FIELDS}
    values.update(DEFAULT_CLAUSES)
    initial = initial_details(order)
    values.update(initial)
    if saved:
        values.update(saved.values)
    for key in PRESET_FIELDS | {'origin', 'hs_code', 'packing'}:
        if saved and saved.preset_snapshot_id and key in PRESET_FIELDS:
            continue
        if key in initial and initial[key] and not values.get(key):
            values[key] = initial[key]
    for key, default in DEFAULT_CLAUSES.items():
        if not values[key].strip():
            values[key] = default
    return values


def missing_fields(values):
    return [key for key, _, _, _, required, _ in FIELDS if required and not values.get(key, '').strip()]


def details_data(actor, order):
    actor = current_user(actor)
    customer = actor.role == 'customer'
    values = details_values(order)
    editable = order.status in EDITABLE_STATES and (not customer or order.status == 'pending_contract')
    visible_fields = [row for row in FIELDS if not customer or row[0] in BUYER_FIELDS]
    result = {
        'order_id': order.pk, 'revision': order.revision,
        'values': {key: value for key, value in values.items() if not customer or key in BUYER_FIELDS},
        'missing': [key for key in missing_fields(values) if not customer or key in BUYER_FIELDS],
        'template_version': TEMPLATE_VERSION,
        'can_generate': not customer and order.status in EDITABLE_STATES,
        'fields': [dict(key=key, en=en, zh=zh, group=group, required=required, type=kind,
                        editable=editable) for key, en, zh, group, required, kind in visible_fields],
    }
    if not customer:
        result.update(
            clause_defaults=DEFAULT_CLAUSES,
            clause_sections=[dict(key=section, en=en, zh=zh,
                                  fields=[key for key, _, _, group in CLAUSE_FIELDS if group == section])
                             for section, en, zh in CLAUSE_SECTIONS],
        )
        saved = OrderContractDetails.objects.filter(order=order).first()
        result.update(preset_snapshots=preset_snapshot_cards(),
                      applied_snapshot_id=saved.preset_snapshot_id if saved else None)
        stale = bool(saved and saved.proposed_changes and saved.based_on_commercial_version != commercial_version(order))
        snapshot, differences, changes = (current_snapshot(order), {}, {}) if stale else draft_snapshot(order)
        q = snapshot['quote']
        result.update(commercial={
            'quantity': format_scaled(q['quantity_milli'], 3),
            'unit_price': format_scaled(q['unit_price_10000'], 4),
            'unit': q['unit'], 'currency': q['currency'],
            'total': format_scaled(q['total_minor'], 2), 'terms': q['terms'],
        }, has_commercial_changes=bool(differences), draft_stale=stale)
    return result


def validate_values(values):
    if not isinstance(values, dict) or set(values) - {row[0] for row in FIELDS}:
        invalid('contract_details_invalid')
    types = {row[0]: row[5] for row in FIELDS}
    result = {}
    for key, value in values.items():
        limit = 8000 if key in DEFAULT_CLAUSES else 500
        if not isinstance(value, str) or len(value) > limit or any(ord(c) < 32 and c not in '\n\r\t' for c in value):
            invalid('contract_details_invalid')
        value = value.strip()
        if key in DEFAULT_CLAUSES and not value:
            value = DEFAULT_CLAUSES[key]
        if value and types[key] == 'date':
            try:
                if date.fromisoformat(value).isoformat() != value:
                    raise ValueError
            except ValueError:
                invalid('contract_date_invalid')
        if value and types[key] == 'email':
            try:
                validate_email(value)
            except ValidationError:
                invalid('contract_email_invalid')
        result[key] = value
    return result


def preset_data(actor):
    if current_user(actor).role == 'customer':
        raise PermissionDenied
    preset = ContractPreset.objects.filter(pk=1).first()
    return {'revision': preset.revision if preset else 0,
            'values': preset.values if preset else {},
            'snapshots': preset_snapshot_cards(),
            'fields': [dict(key=key, en=en, zh=zh, required=required, type=kind)
                       for key, en, zh, _, required, kind in FIELDS if key in PRESET_FIELDS]}


def preset_snapshot_cards():
    return [dict(id=row.pk, label=row.label, source_revision=row.source_revision,
                 created_at=row.created_at.isoformat(),
                 seller_name=row.values.get('seller_name', ''),
                 bank_name=row.values.get('bank_name', ''),
                 trader1_name=row.values.get('trader1_name', ''),
                 operations_name=row.values.get('operations_name', ''),
                 load_port=row.values.get('load_port', ''))
            for row in ContractPresetSnapshot.objects.all()]


@transaction.atomic
def create_preset_snapshot(*, actor, expected_revision, label):
    actor = require_admin(actor)
    if not isinstance(label, str) or not label.strip() or len(label.strip()) > 100:
        invalid('contract_snapshot_label_invalid')
    preset = ContractPreset.objects.select_for_update().filter(pk=1).first()
    check_revision(expected_revision, preset.revision if preset else 0)
    if not preset:
        invalid('contract_preset_incomplete')
    required = {key for key, _, _, _, needed, _ in FIELDS if key in PRESET_FIELDS and needed}
    if any(not preset.values.get(key, '').strip() for key in required):
        invalid('contract_preset_incomplete')
    snapshot, created = ContractPresetSnapshot.objects.get_or_create(
        source_revision=preset.revision,
        defaults={'label': label.strip(), 'values': deepcopy(preset.values), 'created_by': actor})
    if not created:
        invalid('contract_snapshot_exists')
    record_event(actor=actor, action='contract.snapshot_created',
                 target=f'contract_preset_snapshot:{snapshot.pk}', version=snapshot.source_revision)
    return preset_data(actor)


@transaction.atomic
def apply_preset_snapshot(*, actor, order_id, expected_revision, snapshot_id):
    actor = sales_actor(actor)
    if type(snapshot_id) is not int:
        invalid('contract_snapshot_invalid')
    snapshot = ContractPresetSnapshot.objects.filter(pk=snapshot_id).first()
    if snapshot is None:
        invalid('contract_snapshot_invalid')
    order = save_details(actor=actor, order_id=order_id, expected_revision=expected_revision,
                         values={key: snapshot.values.get(key, '') for key in PRESET_FIELDS})
    OrderContractDetails.objects.filter(order=order).update(preset_snapshot=snapshot)
    record_event(actor=actor, action='contract.snapshot_applied', target=f'order:{order.pk}',
                 company=order.company, version=order.revision,
                 detail={'snapshot_id': snapshot.pk, 'source_revision': snapshot.source_revision})
    return details_data(actor, order)


@transaction.atomic
def save_preset(*, actor, expected_revision, values):
    actor = require_admin(actor)
    if not isinstance(values, dict) or set(values) - PRESET_FIELDS:
        invalid('contract_details_invalid')
    values = validate_values(values)
    preset = ContractPreset.objects.select_for_update().filter(pk=1).first()
    check_revision(expected_revision, preset.revision if preset else 0)
    merged = {**(preset.values if preset else {}), **values}
    if bool(merged.get('corrs_bank')) != bool(merged.get('bank_swift2')):
        invalid('contract_correspondent_incomplete')
    if preset:
        preset.values, preset.revision, preset.updated_by = merged, preset.revision + 1, actor
    else:
        preset = ContractPreset(pk=1, values=merged, revision=1, updated_by=actor)
    preset.save()
    record_event(actor=actor, action='contract.preset_saved', target='contract_preset:1',
                 version=preset.revision, detail={'fields': sorted(values)})
    return preset_data(actor)


@transaction.atomic
def save_details(*, actor, order_id, expected_revision, values, changes=None):
    actor = current_user(actor)
    order = scoped_order(actor, order_id)
    check_revision(expected_revision, order.revision)
    if order.status not in EDITABLE_STATES or (actor.role == 'customer' and order.status != 'pending_contract'):
        invalid('order_locked')
    values = validate_values(values)
    if actor.role == 'customer' and set(values) - BUYER_FIELDS:
        raise PermissionDenied
    merged = {**details_values(order), **values}
    if actor.role == 'customer' and changes is not None:
        raise PermissionDenied
    defaults = {'values': merged, 'updated_by': actor}
    if changes is not None:
        _, differences = changed_snapshot(current_snapshot(order), changes)
        defaults.update(proposed_changes=deepcopy(changes) if differences else {},
                        based_on_commercial_version=commercial_version(order))
    OrderContractDetails.objects.update_or_create(order=order, defaults=defaults)
    order.revision += 1
    order.save(update_fields=['revision'])
    record_event(actor=actor, action='contract.details_saved', target=f'order:{order.pk}',
                 company=order.company, version=order.revision, detail={'fields': sorted(values), 'commercial_draft_changed': changes is not None})
    return order


def number_words(number):
    small = ['ZERO','ONE','TWO','THREE','FOUR','FIVE','SIX','SEVEN','EIGHT','NINE','TEN',
             'ELEVEN','TWELVE','THIRTEEN','FOURTEEN','FIFTEEN','SIXTEEN','SEVENTEEN','EIGHTEEN','NINETEEN']
    tens = ['','','TWENTY','THIRTY','FORTY','FIFTY','SIXTY','SEVENTY','EIGHTY','NINETY']
    if number < 20:
        return small[number]
    if number < 100:
        return tens[number // 10] + ('-' + small[number % 10] if number % 10 else '')
    for scale, name in [(10**18,'QUINTILLION'),(10**15,'QUADRILLION'),(10**12,'TRILLION'),
                        (10**9,'BILLION'),(10**6,'MILLION'),(1000,'THOUSAND'),(100,'HUNDRED')]:
        if number >= scale:
            return number_words(number // scale) + ' ' + name + (' ' + number_words(number % scale) if number % scale else '')


def generation_context(order, *, preview=False):
    values = validate_values(details_values(order))
    missing = missing_fields(values)
    if missing and not preview:
        invalid('contract_details_required')
    if not preview and bool(values['corrs_bank']) != bool(values['bank_swift2']):
        invalid('contract_correspondent_incomplete')
    if not preview and any(values[key] for key in ('trader2_name', 'trader2_email', 'trader2_mobile')) and not all(
            values[key] for key in ('trader2_name', 'trader2_email')):
        invalid('contract_contact_incomplete')
    snapshot, differences, changes = draft_snapshot(order)
    q = snapshot['quote']
    if q['total_minor'] != money_total(q['quantity_milli'], q['unit_price_10000']):
        invalid('quote_invalid')
    if q['currency'] not in ('USD', 'CNY', 'EUR'):
        invalid('currency_invalid')
    today = timezone.localdate()
    if not preview and any(date.fromisoformat(values[key]) < today for key in ('latest_shipment','advance_date')):
        invalid('contract_date_past')
    previous = latest_contract(order)
    version = previous.version + 1 if previous else 1
    currency_name = {'USD':'UNITED STATES DOLLARS', 'EUR':'EUROS', 'CNY':'CHINESE YUAN'}[q['currency']]
    amount_words = currency_name + ' ' + number_words(q['total_minor'] // 100)
    amount_words += ' AND ' + str(q['total_minor'] % 100).zfill(2) + '/100 ONLY'
    return {
        'template_version': TEMPLATE_VERSION, 'is_preview':preview, 'missing_fields':missing,
        'contract_no': f'DHE-{order.created_at:%Y%m%d}-{order.pk:06d}-V{version}',
        'contract_date': today.isoformat(), 'order_id': order.pk,
        'inquiry_id': order.inquiry_id, 'accepted_quote_id': order.accepted_quote_id,
        'company_revision': order.company.revision,
        'details': {key:('[To be completed]' if preview and key in missing else value) for key,value in values.items()}, 'snapshot': snapshot, 'commercial_changes': changes,
        'commercial_differences': differences,
        'grade': snapshot['product']['model'], 'currency': q['currency'],
        'quantity': format_scaled(q['quantity_milli'], 3), 'unit': q['unit'],
        'unit_price': format_scaled(q['unit_price_10000'], 4),
        'amount': format_scaled(q['total_minor'], 2), 'amount_words': amount_words,
        'currency_name': currency_name, 'terms': q['terms'],
        'requirements': snapshot.get('inquiry', {}).get('details', {}).get('requirements', ''),
    }


def render_contract(context):
    return render_to_string('contracts/xjp.html', {'c': context})


def render_pdf(rendered):
    try:
        result = subprocess.run([sys.executable, str(settings.BASE_DIR / 'tools' / 'render_contract_pdf.py')],
                                input=rendered.encode('utf-8'), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                timeout=60, check=True)
        if not result.stdout.startswith(b'%PDF-'):
            raise ValueError('Missing PDF output')
        return result.stdout
    except (OSError, subprocess.SubprocessError, ValueError):
        invalid('contract_renderer_unavailable')


def prepare(*, actor, order_id, expected_revision, preview=False):
    actor = sales_actor(actor)
    order = scoped_order(actor, order_id)
    check_revision(expected_revision, order.revision)
    if order.status not in EDITABLE_STATES:
        invalid('order_locked')
    return order, generation_context(order, preview=preview)


def generate_contract(*, actor, order_id, expected_revision, reason='', pause_acknowledgement=False):
    order, context = prepare(actor=actor, order_id=order_id, expected_revision=expected_revision)
    reason = note_text(reason, required=latest_contract(order) is not None or bool(context['commercial_differences']))
    if type(pause_acknowledgement) is not bool or (order.status == 'executing' and not pause_acknowledgement):
        invalid('pause_acknowledgement_required')
    rendered = render_contract(context)
    context['rendered_sha256'] = sha256(rendered.encode('utf-8')).hexdigest()
    # Do not hold a database write lock while starting Chromium.
    pdf = render_pdf(rendered)
    with file_transaction():
        fresh, latest_context = prepare(actor=actor, order_id=order_id, expected_revision=expected_revision)
        if {key: value for key, value in context.items() if key != 'rendered_sha256'} != latest_context:
            invalid('version_conflict')
        contract = upload_contract(
            actor=actor, order_id=order_id, expected_revision=expected_revision,
            uploaded_file=SimpleUploadedFile(context['contract_no'] + '.pdf', pdf, content_type='application/pdf'),
            reason=reason, changes=context['commercial_changes'] or ({} if fresh.status == 'executing' else None),
            generation_snapshot=context)
        OrderContractDetails.objects.update_or_create(order=fresh, defaults={
            'values':context['details'],
            'updated_by':sales_actor(actor), 'proposed_changes':{},
            'based_on_commercial_version':contract.order_revision.version})
        return contract
