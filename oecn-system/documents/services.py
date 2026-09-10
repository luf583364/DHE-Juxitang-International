"""File transactions must surround the outermost business atomic block."""
from contextlib import contextmanager
from contextvars import ContextVar
from hashlib import sha256
from uuid import uuid4

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import connection, transaction
from django.http import Http404

from accounts.policies import current_user, require_admin, require_company
from documents.models import StoredDocument
from documents import storage
from events.services import record_event

_created_files = ContextVar('document_transaction_files', default=None)


@contextmanager
def file_transaction():
    """Roll back DB + this operation's files, including nested service failures.

    Use instead of an outer transaction.atomic() for a business operation which
    uploads files. Django has no rollback hook; accepting unmanaged outer DB
    transactions would silently leave orphan files when that caller rolls back.
    Existing documents are never part of cleanup. TestCase's enclosing rollback
    is allowed; its temporary MEDIA_ROOT is cleaned by the test fixture.
    """
    inherited = _created_files.get()
    if inherited is None and any(not getattr(block, '_from_testcase', False) for block in connection.atomic_blocks):
        raise RuntimeError('file_transaction must be the outermost business transaction')
    created = []
    token = _created_files.set(created)
    try:
        with transaction.atomic():
            yield
            if connection.needs_rollback:
                raise RuntimeError('file transaction marked for rollback')
            # A caller may catch a nested savepoint rollback; its new row then
            # disappeared even though this outer operation can still commit.
            for path in created[:]:
                if not StoredDocument.objects.filter(storage_name=path.name).exists():
                    path.unlink(missing_ok=True)
                    created.remove(path)
    except BaseException:
        for path in reversed(created):
            path.unlink(missing_ok=True)
        raise
    else:
        if inherited is not None:
            inherited.extend(created)
    finally:
        _created_files.reset(token)


def store_document(*, actor, company_id, kind, uploaded_file):
    with file_transaction():
        actor = current_user(actor)
        if kind not in StoredDocument.Kind.values or (kind == 'product') != (company_id is None):
            raise ValidationError('invalid_document_kind', code='invalid_document_kind')
        if kind == 'product':
            require_admin(actor)
            company = None
        else:
            if not isinstance(company_id, int) or isinstance(company_id, bool):
                raise ValidationError('invalid_company', code='invalid_company')
            company = require_company(actor, company_id)
            if kind == 'contract' and actor.role not in ('sales', 'admin'):
                raise PermissionDenied
        original_name, raw, content_type, extension = storage.validate_upload(uploaded_file)
        storage_name = uuid4().hex + extension
        path = storage.document_path(storage_name)
        storage.write_file(path, raw)
        _created_files.get().append(path)
        document = StoredDocument.objects.create(
            company=company, uploaded_by=actor, kind=kind, original_name=original_name,
            storage_name=storage_name, content_type=content_type, size=len(raw), sha256=sha256(raw).hexdigest())
        record_event(actor=actor, action='document.uploaded', target=f'document:{document.pk}',
                     company=company, detail={'kind': kind, 'size': len(raw), 'sha256': document.sha256})
        return document


def accessible_document(*, actor, document_id):
    actor = current_user(actor)
    document = StoredDocument.objects.filter(pk=document_id).first()
    if document is None:
        raise Http404
    if document.company_id is not None:
        require_company(actor, document.company_id)
    elif document.kind != 'product':
        raise PermissionDenied
    return document
