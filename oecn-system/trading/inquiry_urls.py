from django.urls import path
from trading import inquiry_views as views

urlpatterns = [
    path('inquiries/', views.inquiries),
    path('inquiries/<int:inquiry_id>/', views.inquiry_detail),
    path('inquiries/<int:inquiry_id>/submit/', views.inquiry_submit),
    path('inquiries/<int:inquiry_id>/changes/', views.inquiry_change),
    path('inquiries/<int:inquiry_id>/clarify-product/', views.inquiry_clarify),
]
