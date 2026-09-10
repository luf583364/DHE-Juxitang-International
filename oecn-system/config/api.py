"""Small common HTTP boundary; services remain the authorization authority."""
from functools import wraps
import json
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import OperationalError
from django.http import Http404, JsonResponse
from django.views.decorators.http import require_http_methods


def endpoint(*methods, public=False):
    def decorate(view):
        @wraps(view)
        @require_http_methods(methods)
        def wrapped(request, *args, **kwargs):
            if not public and not request.user.is_authenticated:
                return JsonResponse({'error': 'authentication_required'}, status=401)
            try:
                return view(request, *args, **kwargs)
            except PermissionDenied:
                return JsonResponse({'error': 'forbidden'}, status=403)
            except Http404:
                return JsonResponse({'error': 'not_found'}, status=404)
            except ValidationError as error:
                if hasattr(error, 'error_dict'):
                    fields = {key: [item.code or 'invalid' for item in values]
                              for key, values in error.error_dict.items()}
                    return JsonResponse({'error': 'validation_failed', 'fields': fields}, status=400)
                codes = [item.code or 'invalid' for item in error.error_list]
                return JsonResponse({'error': codes[0], 'errors': codes},
                                    status=409 if codes[0] in {'version_conflict', 'state_conflict'} else 400)
            except OperationalError:
                return JsonResponse({'error': 'service_unavailable'}, status=503)
        return wrapped
    return decorate


def payload(request, allowed, required=()):
    if request.content_type != 'application/json' or len(request.body) > 65536:
        raise ValidationError('invalid_request', code='invalid_request')
    try:
        data = json.loads(request.body)
    except (ValueError, UnicodeError, RecursionError):
        raise ValidationError('invalid_json', code='invalid_json') from None
    if not isinstance(data, dict) or set(data) - set(allowed) or set(required) - set(data):
        raise ValidationError('invalid_fields', code='invalid_fields')
    pending = [(data, 0)]
    while pending:
        value, depth = pending.pop()
        if depth > 32:
            raise ValidationError('invalid_json', code='invalid_json')
        if isinstance(value, dict):
            pending.extend((item, depth + 1) for pair in value.items() for item in pair)
        elif isinstance(value, list):
            pending.extend((item, depth + 1) for item in value)
        elif isinstance(value, str):
            try:
                value.encode('utf-8')
            except UnicodeError:
                raise ValidationError('invalid_json', code='invalid_json') from None
    return data
