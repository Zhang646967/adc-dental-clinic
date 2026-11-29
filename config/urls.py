from django.contrib.auth import views as auth_views
from django.urls import path, include
from workspaces.views import WorkspaceLoginView
from adc_core import views
from adc_core.entry_views import system_entry
from portal import views as portal_views
from portal import course_roles, patient_billing, patient_funds
from portal import service_views
from scheduling import service_content_views
from registry import branch_views
from portal import reschedule_views as portal_reschedule_views
from care import views as care_views
from assistants import views as ai_views
from finance import views as finance_views
from operations import views as operations_views
from care import correction_views

handler500 = 'adc_core.request_trace.server_error'

urlpatterns = [
    path('', include('supplies.urls')),
    path('', include('clinical.prescription_urls')),
    path('',include('clinical.copy_urls')),
    path('', include('insurance.urls')),
    path('',include('portal.account_urls')),
    path('', include('clinical.urls')),
    path('', include('portal.relationship_urls')),
    path('start/', system_entry, name='system_entry'),
    path('services/', service_views.catalogue, name='public_services'),
    path('services/<int:service_id>/', service_views.detail, name='public_service_detail'),
    path('care/guides/<str:category>/', service_views.guide, name='public_service_guide'),
    path('clinics/', service_views.clinics, name='public_clinics'),
    path('clinics/<int:pk>/', service_views.clinic_detail, name='public_clinic_detail'),
    path('dentists/', service_views.dentists, name='public_dentists'),
    path('dentists/<int:pk>/', service_views.dentist_detail, name='public_dentist_detail'),
    path('',include('registry.profile_urls')),
    path('',include('finance.management_urls')),
    path('clinic-directory/', branch_views.maintain, name='branch_directory_maintain'),
    path('scheduling/service-content/', service_content_views.home, name='service_content_home'),
    path('scheduling/service-content/<int:pk>/preview/', service_content_views.preview, name='service_content_preview'),
    path('api/mini/v1/', include('portal.mini_urls')),
    path("", include("reception.urls")),
    path("", include("scheduling.resource_urls")),
    path("", include("operations.urls")),
    path("", include("finance.reconciliation_urls")),
    path("", include("finance.daily_urls")),
    path("", include("equipment.urls")),
    path("", include("finance.cash_urls")),
    path("", include("notifications.urls")),
    path("", include("coordination.task_urls")),
    path("", include("scheduling.front_coordination_urls")),
    path("", include("scheduling.availability_urls")),
    path("", include("registry.directory_urls")),
    path("", include("patients.contact_urls")),
    path("", include("registry.catalog_urls")),
    path('', include('accounts.governance_urls')),
    path("", include("workspaces.urls")),
    path("", include("coordination.urls")),
    path("", include("guidance.urls")),
    path("finance/", finance_views.quarters, name="finance_quarters"),
    path("finance/<int:pk>/", finance_views.detail, name="quarter_detail"),
    path("finance/<int:pk>/cost/<int:cost_pk>/", finance_views.cost, name="quarter_cost"),
    path("finance/<int:pk>/export/", finance_views.export, name="quarter_export"),
    path("operations/", operations_views.dashboard, name="operations_dashboard"),
    path("corrections/", correction_views.listing, name="corrections"),
    path("care/<int:pk>/correction/", correction_views.create, name="correction_create"),
    path("corrections/<int:pk>/", correction_views.detail, name="correction_detail"),
    path("portal/login/", portal_views.PortalLoginView.as_view(), name="portal_login"),
    path("portal/", portal_views.home, name="portal_home"),
    path("portal/appointments/", portal_views.appointments, name="portal_appointments"),
    path("portal/report-notices/", portal_views.examination_notices, name="portal_report_notices"),
    path("portal/report-notices/<int:pk>/read/", portal_views.examination_notice_read, name="portal_report_notice_read"),
    path("portal/slots/", portal_views.slots, name="portal_slots"),
    path("portal/book/confirm/", portal_views.booking_preview, name="portal_confirm"),
    path("portal/booking-result/", portal_views.booking_result, name="portal_booking_result"),
    path("portal/visits/<int:pk>/", portal_views.visit, name="portal_visit"),
    path("portal/visits/<int:pk>/examinations/<int:order_id>/", portal_views.examination, name="portal_examination"),
    path("portal/visits/<int:pk>/cancel/", portal_views.cancel, name="portal_cancel"),
    path("portal/visits/<int:pk>/reschedule/", portal_reschedule_views.reschedule, name="portal_reschedule"),
    path("portal/invoices/<int:pk>/", care_views.portal_invoice, name="portal_invoice"),
    path("portal/billing/", patient_billing.web, name="portal_billing"),
    path("portal/funds/", patient_funds.web, name="portal_funds"),
    path("portal/help/", portal_views.help_page, name="portal_help"),
    path("portal/assistant/", ai_views.patient_page, name="portal_assistant"),
    path("assistant/", ai_views.staff_page, name="staff_assistant"),
    path("api/assistant/<str:audience>/", ai_views.chat_api, name="assistant_api"),
    path("care/<int:pk>/", care_views.workspace, name="care_workspace"),
    path("care/<int:pk>/complete/", care_views.complete, name="care_complete"),
    path("invoices/<int:pk>/", care_views.invoice_detail, name="invoice_detail"),
    path("health/", views.health, name="health"),
    path("accounts/login/", WorkspaceLoginView.as_view(template_name="registration/login.html"), name="login"),
    path("accounts/course-role/", course_roles.prefill, {"channel": "staff"}, name="staff_course_role"),
    path("accounts/course-experience/", course_roles.enter_experience, name="course_experience_login"),
    path("accounts/logout/", auth_views.LogoutView.as_view(), name="logout"),
    path('workspace/', views.dashboard, name='dashboard'),
    path('', service_views.landing, name='public_home'),
    path("patients/", views.patient_list, name="patients"),
    path("patients/new/", views.patient_create, name="patient_create"),
    path("patients/lookup/", views.patient_lookup, name="patient_lookup"),
    path("patients/<int:pk>/", views.patient_detail, name="patient_detail"),
    path("visits/", views.visit_list, name="visits"),
    path("visits/new/", views.visit_create, name="visit_create"),
    path("visits/<int:pk>/", views.visit_detail, name="visit_detail"),
    path("visits/<int:pk>/reschedule/", views.visit_reschedule, name="visit_reschedule"),
    path("slots/new/", views.slot_create, name="slot_create"),
]
