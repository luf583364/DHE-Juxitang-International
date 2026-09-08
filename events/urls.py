from django.urls import path

from events import views

urlpatterns = [
    path('notifications/', views.notifications, name='notifications'),
    path('notifications/<int:notification_id>/read/', views.mark_read, name='notification-read'),
    path('test-mail/', views.test_mail, name='test-mail'),
    path('audit/', views.audit, name='audit'),
]
