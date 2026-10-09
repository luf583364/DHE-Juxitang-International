from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import FileResponse, Http404, JsonResponse

from config.api import endpoint
from documents.services import accessible_document, store_document
from documents.storage import document_path
from documents.models import StoredDocument
from accounts.policies import companies_for
from django.db.models import Q
from events.services import record_event


@endpoint('GET')
def document_list(request):
    rows = StoredDocument.objects.filter(Q(company__in=companies_for(request.user)) |
        Q(company__isnull=True, kind='product')).order_by('-id')
    return JsonResponse({'documents': [{'id': row.pk, 'name': row.original_name,
        'kind': row.kind, 'size': row.size, 'created_at': row.created_at} for row in rows]})


@endpoint('POST')
def upload(request):
    # Access POST first: multipart parsing runs the streaming size-limit handler.
    request.POST
    if getattr(request, 'document_upload_error', None):
        raise ValidationError('file_too_large', code='file_too_large')
    if not request.FILES:
        raise ValidationError('file_required', code='file_required')
    if sum(len(files) for _, files in request.FILES.lists()) > 1:
        raise ValidationError('multiple_files_not_allowed', code='multiple_files_not_allowed')
    if (set(request.POST) - {'company_id', 'kind'} or set(request.FILES) != {'file'}
            or len(request.FILES.getlist('file')) != 1):
        raise ValidationError('invalid_fields', code='invalid_fields')
    raw_company = request.POST.get('company_id', '')
    try:
        company_id = int(raw_company) if raw_company else None
    except (ValueError, TypeError):
        raise ValidationError('invalid_company', code='invalid_company') from None
    try:
        doc = store_document(actor=request.user, company_id=company_id,
                             kind=request.POST.get('kind', ''), uploaded_file=request.FILES['file'])
    except OSError:
        return JsonResponse({'error': 'file_storage_unavailable'}, status=503)
    return JsonResponse({'id': doc.pk, 'name': doc.original_name, 'kind': doc.kind,
                         'content_type': doc.content_type, 'size': doc.size,
                         'download_url': f'/app/api/documents/{doc.pk}/download/'}, status=201)


@endpoint('GET')
def download(request, document_id):
    with transaction.atomic():
        document = accessible_document(actor=request.user, document_id=document_id)
        try:
            handle = document_path(document.storage_name).open('rb')
        except FileNotFoundError:
            raise Http404 from None
        except OSError:
            return JsonResponse({'error': 'file_storage_unavailable'}, status=503)
        try:
            record_event(actor=request.user, action='document.downloaded', target=f'document:{document.pk}',
                         company=document.company, detail={'kind': document.kind, 'sha256': document.sha256})
            inline = request.GET.get('inline') == '1' and document.content_type in {
                'application/pdf', 'image/png', 'image/jpeg',
            }
            response = FileResponse(handle, content_type=document.content_type,
                                    as_attachment=not inline, filename=document.original_name)
        except BaseException:
            handle.close()
            raise
        response['X-Content-Type-Options'] = 'nosniff'
        response['Cache-Control'] = 'private, no-store'
        response['Content-Security-Policy'] = "default-src 'none'; sandbox"
        if inline:
            response['X-Frame-Options'] = 'SAMEORIGIN'
            response['Content-Security-Policy'] += "; frame-ancestors 'self'"
        return response
