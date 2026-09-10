from django.urls import include, path

urlpatterns = [path('app/api/', include('events.urls'))]
