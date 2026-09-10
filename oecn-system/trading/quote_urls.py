from django.urls import path
from trading import quote_views as views

app_name = 'quotes'
urlpatterns = [
    path('inquiries/<int:inquiry_id>/quotes/', views.inquiry_quotes, name='inquiry-quotes'),
    path('quotes/<int:quote_id>/', views.detail, name='detail'),
    path('quotes/<int:quote_id>/publish/', views.publish, name='publish'),
    path('quotes/<int:quote_id>/withdraw/', views.withdraw, name='withdraw'),
    path('quotes/<int:quote_id>/accept/', views.accept, name='accept'),
]
