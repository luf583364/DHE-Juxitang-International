from django.http import JsonResponse
from django.urls import include, path, re_path
from django.conf import settings
from django.views.static import serve
from trading.page_views import workspace
from trading.home_views import home
from trading.support_views import support_config, support_messages

urlpatterns = [
    path('app/api/support/config/', support_config),
    path('app/api/support/messages/', support_messages),
    path('', home),
    path('app/', workspace),
    path('health/', lambda request: JsonResponse({'service': 'oecn-trial', 'status': 'ok'})),
    path('app/', include('accounts.urls')),
    path('app/', include('accounts.page_urls')),
    path('app/api/', include('events.urls')),
    path('app/api/', include('trading.urls')),
    path('app/api/', include('trading.inquiry_urls')),
    path('app/api/', include('trading.quote_urls')),
    path('app/api/', include('trading.contract_urls')),
    path('app/api/documents/', include('documents.urls')),
]

if settings.SERVE_LOCAL_STATIC:
    urlpatterns.append(re_path(r'^static/(?P<path>.*)$', serve,
                              {'document_root': settings.BASE_DIR / 'static', 'show_indexes': False}))
