from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import Group
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme

from apps.assets.models import Asset, AssetCategory
from apps.audit_logs.models import AuditLog
from apps.maintenance.models import MaintenanceTicket, TicketStatusHistory
from apps.notifications.models import Notification
from apps.technicians.models import TechnicianProfile, WorkOrder
from apps.messaging.models import TicketMessage

from .forms import AssetForm, AssetVerificationForm, AssignmentForm, OfficerReviewForm, TicketForm, TicketMessageForm, WorkOrderUpdateForm
from .rbac import ROLES, dashboard_for, role_required
from .workflow import audit, change_ticket_status


def login_view(request):
    if request.user.is_authenticated:
        return redirect(dashboard_for(request.user))
    error = None
    if request.method == 'POST':
        identifier = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')
        from django.contrib.auth import get_user_model
        User = get_user_model()
        match = User.objects.filter(email__iexact=identifier).first()
        username = match.username if match else identifier
        user = authenticate(request, username=username, password=password)
        if user and user.is_active:
            login(request, user)
            audit(request, 'LOGIN', user)
            next_url = request.GET.get('next')
            if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
                return redirect(next_url)
            return redirect(dashboard_for(user))
        error = 'Invalid credentials or inactive account.'
    return render(request, 'login_page/code.html', {'error': error})


@login_required
def logout_view(request):
    if request.method == 'POST':
        audit(request, 'LOGOUT', request.user)
        logout(request)
        return redirect('core:login')
    return render(request, 'core/confirm_logout.html')


@login_required
def access_pending(request):
    if request.user.role_codes or request.user.is_superuser:
        return redirect(dashboard_for(request.user))
    return render(request, 'core/access_pending.html', status=403)


@login_required
def system_admin_dashboard(request):
    if not (request.user.is_superuser or request.user.has_role(ROLES['SYSTEM_ADMIN'])):
        raise PermissionDenied
    User = get_user_model()
    context = {
        'active_users': User.objects.filter(is_active=True).count(),
        'inactive_users': User.objects.filter(is_active=False).count(),
        'unassigned_users': User.objects.filter(groups=None, is_superuser=False).distinct(),
        'asset_count': Asset.objects.count(),
        'ticket_count': MaintenanceTicket.objects.count(),
        'recent_audits': AuditLog.objects.select_related('user')[:10],
        'role_counts': [(group.name, group.user_set.count()) for group in Group.objects.order_by('name')],
    }
    return render(request, 'core/system_admin_dashboard.html', context)


@role_required(ROLES['REQUESTER'])
def requester_dashboard(request):
    tickets = MaintenanceTicket.objects.filter(requester=request.user).select_related('asset').order_by('-reported_at')
    return render(request, 'core/dashboard.html', {'title': 'Requester Dashboard', 'tickets': tickets, 'mode': 'requester'})


@login_required
def requester_qr_asset(request, token=None):
    asset = get_object_or_404(Asset, qr_token=token, qr_active=True) if token else Asset.objects.filter(qr_active=True).first()
    return render(request, 'core/asset_detail.html', {'asset': asset})


@role_required(ROLES['REQUESTER'])
def requester_report_issue(request, token=None):
    initial = {}
    if token:
        initial['asset'] = get_object_or_404(Asset, qr_token=token, qr_active=True)
    form = TicketForm(request.POST or None, request.FILES or None, initial=initial)
    if request.method == 'POST' and form.is_valid():
        with transaction.atomic():
            ticket = form.save(commit=False)
            ticket.requester = request.user
            ticket.status = 'Awaiting Asset Verification' if ticket.report_type == 'UNREGISTERED' else 'Submitted'
            ticket.save()
            TicketStatusHistory.objects.create(ticket=ticket, new_status=ticket.status, remarks='Ticket submitted by requester.', changed_by=request.user)
            if ticket.status == 'Awaiting Asset Verification':
                recipients = Group.objects.get_or_create(name=ROLES['PROPERTY_CUSTODIAN'])[0].user_set.filter(is_active=True)
                notification_url = f'/property/asset-verification/{ticket.ticket_number}/'
            else:
                officer_role = ROLES['MAINTENANCE_OFFICER'] if ticket.route_type == 'FACILITY' else ROLES['MIS_ADMINISTRATOR']
                recipients = Group.objects.get_or_create(name=officer_role)[0].user_set.filter(is_active=True)
                notification_url = f'/officer/tickets/{ticket.ticket_number}/'
            for recipient in recipients:
                Notification.objects.create(user=recipient, message=f'New ticket {ticket.ticket_number}: {ticket.status}.', url=notification_url)
            audit(request, 'TICKET_SUBMITTED', ticket)
        return redirect('core:requester_ticket_details', ticket_number=ticket.ticket_number)
    return render(request, 'core/form_page.html', {'title': 'Report a Maintenance Concern', 'form': form, 'submit_label': 'Submit Ticket'})


@role_required(ROLES['REQUESTER'])
def requester_my_tickets(request):
    tickets = MaintenanceTicket.objects.filter(requester=request.user).select_related('asset').order_by('-reported_at')
    return render(request, 'core/ticket_list.html', {'title': 'My Maintenance Tickets', 'tickets': tickets})


def _can_view_ticket(user, ticket):
    if user.is_superuser or ticket.requester_id == user.id:
        return True
    if ticket.route_type == 'FACILITY' and user.has_role(ROLES['MAINTENANCE_OFFICER'], ROLES['PROPERTY_CUSTODIAN']):
        return True
    if ticket.route_type == 'IT' and user.has_role(ROLES['MIS_ADMINISTRATOR']):
        return True
    try:
        return ticket.work_order.technician.user_id == user.id
    except WorkOrder.DoesNotExist:
        return False


@login_required
def requester_ticket_details(request, ticket_number):
    ticket = get_object_or_404(MaintenanceTicket.objects.select_related('asset', 'requester'), ticket_number=ticket_number)
    if not _can_view_ticket(request.user, ticket):
        raise PermissionDenied
    if request.method == 'POST' and ticket.requester_id == request.user.id and ticket.status == 'For Requester Confirmation':
        resolution = request.POST.get('resolution')
        if resolution == 'resolved':
            change_ticket_status(request, ticket, 'Closed', 'Requester confirmed resolution.')
        elif resolution == 'unresolved':
            change_ticket_status(request, ticket, 'Reopened', request.POST.get('remarks', 'Requester reported unresolved work.'))
        return redirect('core:requester_ticket_details', ticket_number=ticket.ticket_number)
    return render(request, 'core/ticket_detail.html', {'ticket': ticket})


@role_required(ROLES['PROPERTY_CUSTODIAN'])
def property_dashboard(request):
    awaiting = MaintenanceTicket.objects.filter(status='Awaiting Asset Verification').select_related('requester', 'issue_category')
    return render(request, 'core/dashboard.html', {'title': 'Property Custodian Dashboard', 'assets': Asset.objects.all(), 'awaiting_verification': awaiting, 'mode': 'property'})


@role_required(ROLES['PROPERTY_CUSTODIAN'])
def property_asset_management(request):
    form = AssetForm(request.POST or None, request.FILES or None)
    if request.method == 'POST' and form.is_valid():
        asset = form.save()
        audit(request, 'ASSET_REGISTERED', asset)
        return redirect('core:property_asset_management')
    return render(request, 'core/asset_management.html', {'assets': Asset.objects.select_related('category'), 'form': form})


@role_required(ROLES['PROPERTY_CUSTODIAN'])
def property_asset_verification(request, ticket_number):
    ticket = get_object_or_404(MaintenanceTicket, ticket_number=ticket_number, status='Awaiting Asset Verification')
    form = AssetVerificationForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        decision = form.cleaned_data['decision']
        if decision == 'LINK':
            ticket.asset = form.cleaned_data['existing_asset']
            ticket.report_type = 'REGISTERED'
        elif decision == 'REGISTER':
            category, _ = AssetCategory.objects.get_or_create(name=ticket.category or 'Unverified Asset', defaults={'route_type': ticket.route_type})
            next_number = Asset.objects.count() + 1
            ticket.asset = Asset.objects.create(
                name=ticket.temporary_asset_name or 'Unregistered Asset', code=f'RMMCMI-NEW-{next_number:05d}',
                category=category, building=ticket.building, floor=ticket.floor, room=ticket.room_or_area,
                responsible_office=ticket.responsible_office,
            )
            ticket.report_type = 'REGISTERED'
        else:
            ticket.report_type = 'LOCATION'
        ticket.save()
        change_ticket_status(request, ticket, 'Asset Verified', f'Property Custodian decision: {form.cleaned_data["decision"]}.')
        officer_role = ROLES['MAINTENANCE_OFFICER'] if ticket.route_type == 'FACILITY' else ROLES['MIS_ADMINISTRATOR']
        for officer in Group.objects.get_or_create(name=officer_role)[0].user_set.filter(is_active=True):
            Notification.objects.create(user=officer, message=f'Verified ticket {ticket.ticket_number} is ready for review.', url=f'/officer/tickets/{ticket.ticket_number}/')
        audit(request, 'ASSET_VERIFIED', ticket, {'decision': decision})
        return redirect('core:property_dashboard')
    return render(request, 'core/asset_verification.html', {'ticket': ticket, 'form': form})


def _officer_route(user):
    if user.has_role(ROLES['MAINTENANCE_OFFICER']):
        return 'FACILITY'
    if user.has_role(ROLES['MIS_ADMINISTRATOR']):
        return 'IT'
    if user.is_superuser:
        return None
    raise PermissionDenied


@role_required(ROLES['MAINTENANCE_OFFICER'], ROLES['MIS_ADMINISTRATOR'])
def officer_dashboard(request):
    route = _officer_route(request.user)
    tickets = MaintenanceTicket.objects.select_related('asset', 'requester').order_by('-reported_at')
    if route:
        tickets = tickets.filter(route_type=route)
    return render(request, 'core/ticket_list.html', {'title': 'Officer Ticket Queue', 'tickets': tickets, 'officer': True})


@role_required(ROLES['MAINTENANCE_OFFICER'], ROLES['MIS_ADMINISTRATOR'])
def officer_ticket_review(request, ticket_number):
    ticket = get_object_or_404(MaintenanceTicket, ticket_number=ticket_number)
    route = _officer_route(request.user)
    if route and route != ticket.route_type:
        raise PermissionDenied
    review_form = OfficerReviewForm(request.POST or None, instance=ticket)
    assignment_form = AssignmentForm(request.POST or None, route_type=ticket.route_type)
    priority_score = ticket.priority_suggestion()
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'review' and review_form.is_valid():
            review_form.save()
            change_ticket_status(request, ticket, 'Under Review', ticket.officer_remarks)
        elif action == 'assign' and assignment_form.is_valid():
            technician = assignment_form.cleaned_data['technician']
            work_order, _ = WorkOrder.objects.update_or_create(ticket=ticket, defaults={'technician': technician, 'assigned_by': request.user, 'status': 'Assigned'})
            change_ticket_status(request, ticket, 'Assigned', f'Assigned to {technician.name}.')
            Notification.objects.create(user=technician.user, message=f'Work order {work_order.number} assigned to you.', url=f'/technician/work-orders/{work_order.number}/')
            audit(request, 'TECHNICIAN_ASSIGNED', work_order)
        elif action == 'reject':
            change_ticket_status(request, ticket, 'Rejected', request.POST.get('remarks', 'Rejected by reviewing officer.'))
        elif action == 'approve_completion' and ticket.status == 'Completed':
            change_ticket_status(request, ticket, 'For Requester Confirmation', 'Completion approved by authorized officer.')
        return redirect('core:officer_ticket_review', ticket_number=ticket.ticket_number)
    return render(request, 'core/officer_review.html', {'ticket': ticket, 'review_form': review_form, 'assignment_form': assignment_form, 'priority_score': priority_score})


@role_required(ROLES['FACILITY_TECHNICIAN'], ROLES['MIS_TECHNICIAN'])
def technician_dashboard(request):
    profile = get_object_or_404(TechnicianProfile, user=request.user)
    work_orders = profile.work_orders.filter(ticket__route_type=profile.technician_type).select_related('ticket', 'ticket__asset')
    return render(request, 'core/workorder_list.html', {'work_orders': work_orders})


@role_required(ROLES['FACILITY_TECHNICIAN'], ROLES['MIS_TECHNICIAN'])
def technician_work_order(request, work_order_number):
    profile = get_object_or_404(TechnicianProfile, user=request.user)
    work_order = get_object_or_404(WorkOrder.objects.select_related('ticket', 'ticket__asset'), number=work_order_number, technician=profile)
    if work_order.ticket.route_type != profile.technician_type:
        raise PermissionDenied('Technician type does not match this work order route.')
    form = WorkOrderUpdateForm(request.POST or None, instance=work_order)
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'reject':
            work_order.status = 'Rejected'
            work_order.rejection_reason = request.POST.get('rejection_reason', '')
            work_order.save()
            change_ticket_status(request, work_order.ticket, 'Under Review', work_order.rejection_reason)
        elif action in {'accept', 'inspect', 'repair', 'complete'} and form.is_valid():
            form.save()
            transitions = {'accept': ('Accepted', 'Accepted'), 'inspect': ('Inspection Ongoing', 'Inspection Ongoing'), 'repair': ('Repair Ongoing', 'Repair Ongoing'), 'complete': ('Completed', 'Completed')}
            work_status, ticket_status = transitions[action]
            work_order.status = work_status
            work_order.save(update_fields=['status', 'updated_at'])
            change_ticket_status(request, work_order.ticket, ticket_status, f'Work order {work_status.lower()}.')
            audit(request, 'WORK_ORDER_UPDATED', work_order, {'status': work_status})
        return redirect('core:technician_work_order', work_order_number=work_order.number)
    return render(request, 'core/workorder_detail.html', {'work_order': work_order, 'form': form})


def _can_message_ticket(user, ticket):
    if ticket.requester_id == user.id:
        return True
    if user.has_role(ROLES['PROPERTY_CUSTODIAN']) and (ticket.temporary_asset_name or ticket.report_type != 'REGISTERED'):
        return True
    if ticket.route_type == 'FACILITY' and user.has_role(ROLES['MAINTENANCE_OFFICER']):
        return True
    if ticket.route_type == 'IT' and user.has_role(ROLES['MIS_ADMINISTRATOR']):
        return True
    try:
        return ticket.work_order.technician.user_id == user.id
    except WorkOrder.DoesNotExist:
        return False


@login_required
def ticket_messages(request, ticket_number):
    ticket = get_object_or_404(MaintenanceTicket.objects.select_related('requester'), ticket_number=ticket_number)
    if not _can_message_ticket(request.user, ticket):
        raise PermissionDenied
    read_only = ticket.status in {'Closed', 'Rejected', 'Cancelled'}
    form = TicketMessageForm(request.POST or None, request.FILES or None)
    if request.method == 'POST':
        if read_only:
            raise PermissionDenied('Closed ticket conversations are read-only.')
        if form.is_valid():
            message = form.save(commit=False)
            message.ticket = ticket
            message.sender = request.user
            message.save()
            audit(request, 'TICKET_MESSAGE_SENT', message)
            return redirect('core:ticket_messages', ticket_number=ticket.ticket_number)
    return render(request, 'core/ticket_messages.html', {'ticket': ticket, 'messages': ticket.messages.select_related('sender'), 'form': form, 'read_only': read_only})


def dev_screens(request):
    return render(request, 'core/dev_screens.html', {'screens': []})


def permission_denied(request, exception=None):
    return render(request, 'core/permission_denied.html', status=403)
