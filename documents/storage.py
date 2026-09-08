"""Private, original-byte storage. Content validation is NOT a malware scanner."""
from io import BytesIO
from pathlib import Path
import re
import warnings

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files.uploadhandler import FileUploadHandler, StopUpload
from PIL import Image, UnidentifiedImageError
from pypdf import PdfReader
from pypdf.errors import PdfReadError

MAX_BYTES = 10 * 1024 * 1024
TYPES = {'.pdf': 'application/pdf', '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg'}


class SizeLimitUploadHandler(FileUploadHandler):
    """Run before Django's temporary-file handler to stop oversize file writes."""
    def __init__(self, request=None):
        super().__init__(request)
        self.received_bytes = 0

    def receive_data_chunk(self, raw_data, start):
        self.received_bytes += len(raw_data)
        if start + len(raw_data) > MAX_BYTES or self.received_bytes > MAX_BYTES:
            self.request.document_upload_error = 'file_too_large'
            raise StopUpload(connection_reset=False)
        return raw_data

    def file_complete(self, file_size):
        return None


def document_path(storage_name):
    if not isinstance(storage_name, str) or not re.fullmatch(r'[0-9a-f]{32}\.(pdf|png|jpg)', storage_name):
        raise ValidationError('invalid_storage_path', code='invalid_storage_path')
    root = Path(settings.MEDIA_ROOT).resolve()
    candidate = root / storage_name
    if candidate.is_symlink() or candidate.resolve().parent != root:
        raise ValidationError('invalid_storage_path', code='invalid_storage_path')
    return candidate


def validate_upload(upload):
    name = getattr(upload, 'name', '')
    if (not isinstance(name, str) or not name or len(name) > 200
            or any(char in name for char in '/\\:') or any(ord(char) < 32 for char in name)):
        raise ValidationError('invalid_file_name', code='invalid_file_name')
    extension = Path(name).suffix.lower()
    if extension not in TYPES:
        raise ValidationError('unsupported_file_type', code='unsupported_file_type')
    if getattr(upload, 'size', 0) > MAX_BYTES:
        raise ValidationError('file_too_large', code='file_too_large')
    data = bytearray()
    for chunk in upload.chunks():
        if len(data) + len(chunk) > MAX_BYTES:
            raise ValidationError('file_too_large', code='file_too_large')
        data.extend(chunk)
    if not data:
        raise ValidationError('empty_file', code='empty_file')
    raw = bytes(data)
    try:
        if extension == '.pdf':
            if not raw.startswith(b'%PDF-') or not raw.rstrip().endswith(b'%%EOF'):
                raise ValueError('invalid PDF framing')
            reader = PdfReader(BytesIO(raw), strict=True)
            if reader.is_encrypted or reader.root_object.get('/Type') != '/Catalog' or not len(reader.pages):
                raise ValueError('unreadable PDF')
        else:
            expected = 'PNG' if extension == '.png' else 'JPEG'
            with warnings.catch_warnings():
                warnings.simplefilter('error', Image.DecompressionBombWarning)
                with Image.open(BytesIO(raw)) as image:
                    if image.format != expected:
                        raise ValueError('extension/content mismatch')
                    image.verify()
                with Image.open(BytesIO(raw)) as image:
                    image.load()
    except (ValueError, OSError, SyntaxError, PdfReadError, UnidentifiedImageError,
            Image.DecompressionBombWarning, Image.DecompressionBombError, KeyError, TypeError, RecursionError):
        raise ValidationError('invalid_file_content', code='invalid_file_content') from None
    return name, raw, TYPES[extension], '.jpg' if extension == '.jpeg' else extension


def write_file(path, raw):
    """Never overwrite an existing document, even on a random-name collision."""
    path.parent.mkdir(parents=True, exist_ok=True)
    created = False
    try:
        with path.open('xb') as output:
            created = True
            output.write(raw)
    except BaseException:
        if created:
            path.unlink(missing_ok=True)
        raise
