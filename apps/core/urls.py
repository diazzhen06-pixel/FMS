from django.urls import path
from django.views.generic import RedirectView

from . import views

app_name = 'core'

urlpatterns = [
    path('', RedirectView.as_view(pattern_name='core:login', permanent=False), name='home'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('access-pending/', views.access_pending, name='access_pending'),
    path('system/dashboard/', views.system_admin_dashboard, name='system_admin_dashboard'),
    path('requester/dashboard/', views.requester_dashboard, name='requester_dashboard'),
    path('assets/qr/<str:token>/', views.requester_qr_asset, name='requester_qr_asset'),
    path('requester/qr-asset/', views.requester_qr_asset, name='requester_qr_asset_preview'),
    path('requester/report-issue/', views.requester_report_issue, name='requester_report_issue'),
    path('requester/report-issue/<str:token>/', views.requester_report_issue, name='requester_report_issue_asset'),
    path('requester/tickets/', views.requester_my_tickets, name='requester_my_tickets'),
    path('requester/tickets/<str:ticket_number>/', views.requester_ticket_details, name='requester_ticket_details'),
    path('property/dashboard/', views.property_dashboard, name='property_dashboard'),
    path('property/assets/', views.property_asset_management, name='property_asset_management'),
    path('property/qr-management/', views.property_qr_management, name='property_qr_management'),
    path('property/assets/<int:asset_id>/qr/', views.property_asset_qr_label, name='property_asset_qr_label'),
    path('property/assets/<int:asset_id>/qr/image.svg', views.property_asset_qr_image, name='property_asset_qr_image'),
    path('property/assets/<int:asset_id>/qr/action/', views.property_asset_qr_action, name='property_asset_qr_action'),
    path('property/asset-verification/<str:ticket_number>/', views.property_asset_verification, name='property_asset_verification'),
    path('officer/dashboard/', views.officer_dashboard, name='officer_dashboard'),
    path('officer/tickets/<str:ticket_number>/', views.officer_ticket_review, name='officer_ticket_review'),
    path('technician/dashboard/', views.technician_dashboard, name='technician_dashboard'),
    path('technician/work-orders/<str:work_order_number>/', views.technician_work_order, name='technician_work_order'),
    path('work-orders/<str:work_order_number>/completion-evidence/', views.work_order_completion_evidence, name='work_order_completion_evidence'),
    path('tickets/<str:ticket_number>/messages/', views.ticket_messages, name='ticket_messages'),
    path('tickets/<str:ticket_number>/evidence/', views.ticket_evidence, name='ticket_evidence'),
    path('ticket-messages/<int:message_id>/attachment/', views.ticket_message_attachment, name='ticket_message_attachment'),
    path('dev/screens/', views.dev_screens, name='dev_screens'),
]
