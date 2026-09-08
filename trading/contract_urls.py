from django.urls import path
from trading import contract_views as views

urlpatterns = [
    path('orders/', views.orders),
    path('orders/<int:order_id>/', views.order_detail),
    path('orders/<int:order_id>/contracts/', views.contract_upload),
    path('contracts/<int:contract_id>/confirm/', views.contract_confirm),
    path('orders/<int:order_id>/execute/', views.execute),
    path('orders/<int:order_id>/cancel/', views.cancel),
    path('orders/<int:order_id>/cancellations/', views.cancellation_apply),
    path('cancellations/<int:cancellation_id>/review/', views.cancellation_review),
]
