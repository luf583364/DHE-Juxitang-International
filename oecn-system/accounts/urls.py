from django.urls import path
from accounts import views, registration

urlpatterns = [
    path('api/registration/captcha/', registration.captcha),
    path('api/registration/code/', registration.send_code),
    path('api/registration/create/', registration.register),
    path('api/registration/mail/', registration.local_mail),
    path('api/session/', views.session_info),
    path('api/login/', views.login_user),
    path('api/logout/', views.logout_user),
    path('api/password/', views.password),
    path('api/invitations/', views.invitations),
    path('api/invitations/accept/', views.accept),
    path('api/invitations/<int:invitation_id>/revoke/', views.invitation_revoke),
    path('api/companies/<int:company_id>/sales/', views.sales_assignment),
    path('api/memberships/', views.member_link),
    path('api/accounts/', views.accounts_list),
    path('api/accounts/<int:user_id>/status/', views.account_status),
]
