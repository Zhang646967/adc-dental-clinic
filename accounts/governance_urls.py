from django.urls import path
from accounts import governance_views as views, mfa_views
from accounts.clinic_maintenance_views import clinic_maintenance
urlpatterns=[
    path('accounts/password/',views.change_own_password,name='own_password_change'),
    path('accounts/mfa/verify/', mfa_views.verify, name='mfa_verify'),
    path('accounts/mfa/enroll/', mfa_views.enroll, name='mfa_enroll'),
    path('accounts/mfa/recovery/', mfa_views.recovery, name='mfa_recovery'),
    path('technical/accounts/',views.listing,name='account_manage_list'),
    path('technical/accounts/new/',views.create,name='account_manage_create'),
    path('technical/accounts/<int:pk>/',views.detail,name='account_manage_detail'),
    path('technical/accounts/<int:pk>/mfa/reset/', mfa_views.admin_reset, name='mfa_admin_reset'),
    path('technical/accounts/<int:pk>/<str:action>/',views.change,name='account_manage_change'),
    path('clinic-admin/modules/', clinic_maintenance, {'page': 'activation'}, name='clinic_module_admin'),
    path('clinic-admin/examinations/', clinic_maintenance, {'page': 'examination'}, name='clinic_examination_admin'),
    path('clinic-admin/catalogue/', clinic_maintenance, {'page': 'catalogue'}, name='clinic_catalogue_admin'),
    path('clinic-admin/duties/', clinic_maintenance, {'page': 'duties'}, name='clinic_duties_admin'),
]
