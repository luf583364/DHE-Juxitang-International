from django.urls import path
from trading import contract_views as views, direct_orders
from trading import contract_generation_views as generation

urlpatterns = [
    path('contract-preset/', generation.preset),
    path('contract-preset/snapshots/', generation.preset_snapshot),
    path('orders/direct/', direct_orders.create),
    path('orders/<int:order_id>/contract-preset/apply/', generation.apply_snapshot),
    path('orders/<int:order_id>/contract-details/', generation.details),
    path('orders/<int:order_id>/contract-preview/', generation.preview),
    path('orders/<int:order_id>/contracts/generate/', generation.generate),
    path('orders/', views.orders),
    path('orders/<int:order_id>/', views.order_detail),
    path('orders/<int:order_id>/contracts/', views.contract_upload),
    path('contracts/<int:contract_id>/confirm/', views.contract_confirm),
    path('orders/<int:order_id>/execute/', views.execute),
    path('orders/<int:order_id>/cancel/', views.cancel),
    path('orders/<int:order_id>/cancellations/', views.cancellation_apply),
    path('cancellations/<int:cancellation_id>/review/', views.cancellation_review),
]
