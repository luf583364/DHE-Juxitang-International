from django.urls import path
from accounts import page_views

urlpatterns = [
    path('register/', page_views.register_page),
    path('login/', page_views.login_page),
    path('join/', page_views.join_page),
    path('password/', page_views.password_page),
]
