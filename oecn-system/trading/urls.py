from django.urls import path
from trading import views

urlpatterns = [
    path('products/', views.products, name='products'),
    path('products/<int:product_id>/', views.product_detail, name='product-detail'),
    path('products/<int:product_id>/move/', views.product_move, name='product-move'),
    path('companies/', views.companies, name='companies'),
    path('companies/<int:company_id>/', views.company_detail, name='company-detail'),
    path('companies/<int:company_id>/submit/', views.company_submit, name='company-submit'),
    path('company-submissions/<int:submission_id>/review/', views.company_review, name='company-review'),
]
