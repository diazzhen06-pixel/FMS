from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import Group
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.http import HttpResponse, Http404
from django.http import FileResponse
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils import timezone
from django.views.decorators.http import require_POST
import secrets
from io import BytesIO
import segno
import mimetypes

from apps.assets.models import Asset, AssetCategory
from apps.audit_logs.models import AuditLog
from apps.maintenance.models import MaintenanceTicket, TicketStatusHistory
from apps.notifications.models import Notification
from apps.technicians.models import TechnicianProfile, WorkOrder
from apps.messaging.models import TicketMessage
from apps.ai_assistant.services import analyze_ticket

from .forms import AssetForm, AssetVerificationForm, AssignmentForm, OfficerReviewForm, TicketForm, TicketMessageForm, WorkOrderUpdateForm
from .rbac import ROLES, dashboard_for, role_required
from .workflow import audit, change_ticket_status


CLOSED_TICKET_STATUSES = ('Closed', 'Completed', 'For Requester Confirmation')


def _ticket_dashboard_context(tickets):
    """Build lightweight decision-support metrics without changing ticket workflows."""
    total = tickets.count()
    completed = tickets.filter(status__in=CLOSED_TICKET_STATUSES).count()
    pending = tickets.exclude(status__in=CLOSED_TICKET_STATUSES + ('Rejected', 'Cancelled')).count()
    critical = tickets.filter(Q(priority='Critical') | Q(requester_urgency='Critical')).count()
    completion_rate = round((completed / total) * 100) if total else 0

    status_groups = [
        {'label': 'Completed', 'value': completed, 'color': '#16845b'},
        {'label': 'In progress', 'value': pending, 'color': '#6d42dc'},
        {'label': 'Other', 'value': max(total - completed - pending, 0), 'color': '#d7dce5'},
    ]
    categories = list(
        tickets.values('category').annotate(value=Count('id')).order_by('-value')[:5]
    )
    max_category = max((item['value'] for item in categories), default=1)
    for item in categories:
        item['label'] = item['category'] or 'General'
        item['percent'] = round(item['value'] / max_category * 100)

    monthly = {}
    for reported_at in tickets.values_list('reported_at', flat=True):
        key = (reported_at.year, reported_at.month)
        monthly[key] = monthly.get(key, 0) + 1
    trend = [
        {'label': __import__('calendar').month_abbr[key[1]], 'value': value}
        for key, value in sorted(monthly.items())[-6:]
    ]
    max_trend = max((item['value'] for item in trend), default=1)
    for item in trend:
        item['percent'] = max(round(item['value'] / max_trend * 100), 8)

    high_priority = tickets.filter(
        Q(priority__in=('High', 'Critical')) | Q(requester_urgency__in=('High', 'Critical'))
    ).exclude(status__in=CLOSED_TICKET_STATUSES).count()
    return {
        'total_count': total, 'pending_count': pending, 'completed_count': completed,
        'critical_count': critical, 'completion_rate': completion_rate,
        'status_groups': status_groups, 'categories': categories, 'ticket_trend': trend,
        'high_priority_count': high_priority,
    }


def login_view(request):
    if request.user.is_authenticated:
        return redirect(dashboard_for(request.user))
    error = 'Your session expired due to inactivity. Please sign in again.' if request.GET.get('expired') else None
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
            request.session.cycle_key()
            audit(request, 'LOGIN', user)
            next_url = request.GET.get('next')
            if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
                return redirect(next_url)
            return redirect(dashboard_for(user))
        error = 'Invalid credentials or inactive account.'
    return render(request, 'login_page/code.html', {'error': error})


@require_POST
@login_required
def logout_view(request):
    audit(request, 'LOGOUT', request.user)
    logout(request)
    return redirect('/login/?signed_out=1')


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
    active_users = User.objects.filter(is_active=True).count()
    inactive_users = User.objects.filter(is_active=False).count()
    total_users = active_users + inactive_users
    unassigned_users = User.objects.filter(groups=None, is_superuser=False).distinct()
    role_counts = [{'label': group.name, 'value': group.user_set.count()} for group in Group.objects.order_by('name')]
    max_role = max((item['value'] for item in role_counts), default=0) or 1
    for item in role_counts:
        item['percent'] = round(item['value'] / max_role * 100)
    ticket_count = MaintenanceTicket.objects.count()
    open_tickets = MaintenanceTicket.objects.exclude(status__in=CLOSED_TICKET_STATUSES + ('Rejected', 'Cancelled')).count()
    context = {
        'active_users': active_users, 'inactive_users': inactive_users,
        'total_users': total_users, 'user_utilization': round(active_users / total_users * 100) if total_users else 0,
        'unassigned_users': unassigned_users, 'unassigned_count': unassigned_users.count(),
        'asset_count': Asset.objects.count(), 'maintenance_assets': Asset.objects.filter(status='Under Maintenance').count(),
        'ticket_count': ticket_count, 'open_tickets': open_tickets,
        'ticket_completion': round((ticket_count - open_tickets) / ticket_count * 100) if ticket_count else 0,
        'recent_audits': AuditLog.objects.select_related('user')[:10],
        'audit_count': AuditLog.objects.count(), 'login_events': AuditLog.objects.filter(action='LOGIN').count(),
        'role_counts': role_counts,
    }
    return render(request, 'core/system_admin_dashboard.html', context)


@role_required(ROLES['REQUESTER'])
def requester_dashboard(request):
    tickets = MaintenanceTicket.objects.filter(requester=request.user).select_related('asset').order_by('-reported_at')
    context = {'title': 'Requester Dashboard', 'tickets': tickets, 'mode': 'requester'}
    context.update(_ticket_dashboard_context(tickets))
    return render(request, 'core/dashboard.html', context)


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
    return render(request, 'core/report_issue_assisted.html', {'title': 'Report a Maintenance Concern', 'form': form, 'submit_label': 'Review and Submit Ticket'})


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
    if user.has_role(ROLES['PROPERTY_CUSTODIAN']) and (
        ticket.status == 'Awaiting Asset Verification' or ticket.report_type != 'REGISTERED'
    ):
        return True
    try:
        return ticket.work_order.technician.user_id == user.id
    except WorkOrder.DoesNotExist:
        return False


@login_required
def ticket_evidence(request, ticket_number):
    ticket = get_object_or_404(MaintenanceTicket, ticket_number=ticket_number)
    if not _can_view_ticket(request.user, ticket):
        raise PermissionDenied('You are not authorized to view evidence for this ticket.')
    if not ticket.evidence:
        raise Http404('No evidence is attached to this ticket.')
    content_type = mimetypes.guess_type(ticket.evidence.name)[0] or 'application/octet-stream'
    response = FileResponse(ticket.evidence.open('rb'), content_type=content_type)
    response['Content-Disposition'] = f'inline; filename="{ticket.ticket_number}-evidence"'
    response['X-Content-Type-Options'] = 'nosniff'
    response['Cache-Control'] = 'private, no-store, max-age=0'
    return response


@login_required
def ticket_message_attachment(request, message_id):
    message = get_object_or_404(TicketMessage.objects.select_related('ticket'), pk=message_id)
    if not _can_message_ticket(request.user, message.ticket):
        raise PermissionDenied('You are not authorized to view this ticket attachment.')
    if not message.attachment:
        raise Http404('No attachment is available.')
    content_type = mimetypes.guess_type(message.attachment.name)[0] or 'application/octet-stream'
    response = FileResponse(message.attachment.open('rb'), content_type=content_type)
    response['Content-Disposition'] = 'inline'
    response['X-Content-Type-Options'] = 'nosniff'
    response['Cache-Control'] = 'private, no-store, max-age=0'
    return response


@login_required
def requester_ticket_details(request, ticket_number):
    ticket = get_object_or_404(MaintenanceTicket.objects.select_related('asset', 'requester'), ticket_number=ticket_number)
    if not _can_view_ticket(request.user, ticket):
        raise PermissionDenied
    read_only_chat = ticket.status in {'Closed', 'Rejected', 'Cancelled'}
    is_message_post = request.method == 'POST' and request.POST.get('action') == 'send_message'
    message_form = TicketMessageForm(
        request.POST if is_message_post else None,
        request.FILES if is_message_post else None,
    )
    chat_open = request.GET.get('chat') == 'open' or is_message_post
    if is_message_post:
        if not _can_message_ticket(request.user, ticket):
            raise PermissionDenied
        if read_only_chat:
            raise PermissionDenied('Closed ticket conversations are read-only.')
        if message_form.is_valid():
            message = message_form.save(commit=False)
            message.ticket = ticket
            message.sender = request.user
            message.save()
            audit(request, 'TICKET_MESSAGE_SENT', message)
            detail_url = reverse('core:requester_ticket_details', args=[ticket.ticket_number])
            return redirect(f'{detail_url}?chat=open#ticket-chat')
    elif request.method == 'POST' and ticket.requester_id == request.user.id and ticket.status == 'For Requester Confirmation':
        resolution = request.POST.get('resolution')
        if resolution == 'resolved':
            change_ticket_status(request, ticket, 'Closed', 'Requester confirmed resolution.')
        elif resolution == 'unresolved':
            change_ticket_status(request, ticket, 'Reopened', request.POST.get('remarks', 'Requester reported unresolved work.'))
        return redirect('core:requester_ticket_details', ticket_number=ticket.ticket_number)
    return render(request, 'core/ticket_detail.html', {
        'ticket': ticket,
        'chat_messages': ticket.messages.select_related('sender'),
        'message_form': message_form,
        'chat_read_only': read_only_chat,
        'chat_open': chat_open,
    })


@role_required(ROLES['PROPERTY_CUSTODIAN'])
def property_dashboard(request):
    awaiting = MaintenanceTicket.objects.filter(status='Awaiting Asset Verification').select_related('requester', 'issue_category')
    assets = Asset.objects.all()
    asset_status = list(assets.values('status').annotate(value=Count('id')).order_by('-value'))
    asset_conditions = list(assets.values('condition').annotate(value=Count('id')).order_by('-value'))
    condition_colors = {'Good': '#16845b', 'Fair': '#377fc0', 'Poor': '#d79a22', 'Critical': '#ba1a1a'}
    for item in asset_conditions:
        item['label'] = item['condition'] or 'Unknown'
        item['color'] = condition_colors.get(item['condition'], '#9aa3b2')
    asset_locations = list(assets.values('building').annotate(value=Count('id')).order_by('-value')[:5])
    max_location = max((item['value'] for item in asset_locations), default=1)
    for item in asset_locations:
        item['label'] = item['building'] or 'Unassigned location'
        item['percent'] = round(item['value'] / max_location * 100)
    asset_total = assets.count()
    context = {
        'title': 'Property Custodian Dashboard', 'assets': assets,
        'awaiting_verification': awaiting, 'mode': 'property', 'asset_status': asset_status,
        'asset_conditions': asset_conditions, 'asset_locations': asset_locations,
        'asset_total': asset_total, 'active_assets': assets.filter(status='Active').count(),
        'maintenance_assets': assets.filter(status='Under Maintenance').count(),
        'critical_assets': assets.filter(condition='Critical').count(),
        'asset_health': round(assets.filter(condition__in=('Good', 'Fair')).count() / asset_total * 100) if asset_total else 0,
    }
    return render(request, 'core/dashboard.html', context)


@role_required(ROLES['PROPERTY_CUSTODIAN'])
def property_asset_management(request):
    form = AssetForm(request.POST or None, request.FILES or None)
    if request.method == 'POST' and form.is_valid():
        asset = form.save()
        audit(request, 'ASSET_REGISTERED', asset)
        return redirect('core:property_asset_management')
    return render(request, 'core/asset_management.html', {'assets': Asset.objects.select_related('category'), 'form': form})


@role_required(ROLES['PROPERTY_CUSTODIAN'])
def property_qr_management(request):
    assets = Asset.objects.select_related('category', 'responsible_office').order_by('code')
    query = request.GET.get('q', '').strip()
    status = request.GET.get('status', '').strip()
    if query:
        assets = assets.filter(
            Q(code__icontains=query) | Q(name__icontains=query) |
            Q(building__icontains=query) | Q(room__icontains=query)
        )
    if status == 'active':
        assets = assets.filter(qr_active=True)
    elif status == 'inactive':
        assets = assets.filter(qr_active=False)
    all_assets = Asset.objects.all()
    context = {
        'assets': assets, 'query': query, 'status_filter': status,
        'qr_total': all_assets.count(), 'qr_active_count': all_assets.filter(qr_active=True).count(),
        'qr_inactive_count': all_assets.filter(qr_active=False).count(),
        'qr_attention_count': all_assets.filter(Q(qr_active=False) | Q(qr_token='')).count(),
    }
    return render(request, 'core/qr_management.html', context)


@role_required(ROLES['PROPERTY_CUSTODIAN'])
def property_asset_qr_label(request, asset_id):
    asset = get_object_or_404(Asset.objects.select_related('category', 'responsible_office'), pk=asset_id)
    scan_url = request.build_absolute_uri(reverse('core:requester_qr_asset', args=[asset.qr_token]))
    return render(request, 'core/asset_qr_label.html', {'asset': asset, 'scan_url': scan_url})


@role_required(ROLES['PROPERTY_CUSTODIAN'])
def property_asset_qr_image(request, asset_id):
    asset = get_object_or_404(Asset, pk=asset_id)
    scan_url = request.build_absolute_uri(reverse('core:requester_qr_asset', args=[asset.qr_token]))
    qr = segno.make(scan_url, error='h')
    output = BytesIO()
    qr.save(output, kind='svg', scale=7, border=2, dark='#131b2e')
    return HttpResponse(output.getvalue(), content_type='image/svg+xml')


@require_POST
@role_required(ROLES['PROPERTY_CUSTODIAN'])
def property_asset_qr_action(request, asset_id):
    asset = get_object_or_404(Asset, pk=asset_id)
    action = request.POST.get('action')
    if action == 'deactivate':
        asset.qr_active = False
        audit(request, 'ASSET_QR_DEACTIVATED', asset)
    elif action == 'activate':
        asset.qr_active = True
        audit(request, 'ASSET_QR_ACTIVATED', asset)
    elif action == 'replace':
        asset.qr_token = secrets.token_urlsafe(32)
        asset.qr_active = True
        audit(request, 'ASSET_QR_REPLACED', asset)
    else:
        raise PermissionDenied('Unsupported QR management action.')
    asset.save(update_fields=['qr_token', 'qr_active', 'updated_at'])
    return redirect('core:property_asset_qr_label', asset_id=asset.pk)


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
    context = {'title': 'Officer Ticket Queue', 'tickets': tickets, 'officer': True, 'dashboard_mode': True}
    context.update(_ticket_dashboard_context(tickets))
    priorities = []
    priority_colors = {'Critical': '#ba1a1a', 'High': '#d56b1f', 'Medium': '#d79a22', 'Low': '#377fc0', 'Pending review': '#9aa3b2'}
    for label in ('Critical', 'High', 'Medium', 'Low'):
        priorities.append({'label': label, 'value': tickets.filter(priority=label).count(), 'color': priority_colors[label]})
    pending_priority = tickets.filter(Q(priority='') | Q(priority__isnull=True)).count()
    if pending_priority:
        priorities.append({'label': 'Pending review', 'value': pending_priority, 'color': priority_colors['Pending review']})
    max_priority = max((item['value'] for item in priorities), default=1)
    for item in priorities:
        item['percent'] = round(item['value'] / max_priority * 100) if max_priority else 0
    context['priorities'] = priorities
    context['priority_review_count'] = pending_priority
    return render(request, 'core/ticket_list.html', context)


@role_required(ROLES['MAINTENANCE_OFFICER'], ROLES['MIS_ADMINISTRATOR'])
def officer_ticket_review(request, ticket_number):
    ticket = get_object_or_404(MaintenanceTicket, ticket_number=ticket_number)
    route = _officer_route(request.user)
    if route and route != ticket.route_type:
        raise PermissionDenied
    review_form = OfficerReviewForm(request.POST or None, instance=ticket)
    assignment_form = AssignmentForm(request.POST or None, route_type=ticket.route_type)
    priority_score = ticket.priority_suggestion()
    ai_analysis = analyze_ticket(ticket)
    work_order = WorkOrder.objects.filter(ticket=ticket).select_related('technician__user').first()
    decision_error = None
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'review' and review_form.is_valid():
            selected_priority = review_form.cleaned_data.get('priority')
            remarks = review_form.cleaned_data.get('officer_remarks', '').strip()
            if selected_priority and selected_priority != ai_analysis['priority'] and not remarks:
                review_form.add_error('officer_remarks', 'Explain why the official priority differs from the AI-assisted recommendation.')
            else:
                review_form.save()
                audit(request, 'AI_TRIAGE_REVIEWED', ticket, {
                    'recommended_priority': ai_analysis['priority'], 'confidence': ai_analysis['confidence'],
                    'official_priority': selected_priority, 'overridden': selected_priority != ai_analysis['priority'],
                })
                change_ticket_status(request, ticket, 'Under Review', ticket.officer_remarks)
                return redirect('core:officer_ticket_review', ticket_number=ticket.ticket_number)
        elif action == 'assign' and assignment_form.is_valid() and ticket.status in {'Submitted', 'Asset Verified', 'Under Review', 'Reopened', 'Reassigned'}:
            technician = assignment_form.cleaned_data['technician']
            work_order, _ = WorkOrder.objects.update_or_create(ticket=ticket, defaults={'technician': technician, 'assigned_by': request.user, 'status': 'Assigned'})
            change_ticket_status(request, ticket, 'Assigned', f'Assigned to {technician.name}.')
            Notification.objects.create(user=technician.user, message=f'Work order {work_order.number} assigned to you.', url=f'/technician/work-orders/{work_order.number}/')
            audit(request, 'TECHNICIAN_ASSIGNED', work_order)
        elif action == 'reject':
            change_ticket_status(request, ticket, 'Rejected', request.POST.get('remarks', 'Rejected by reviewing officer.'))
        elif action == 'approve_completion' and ticket.status == 'Completed':
            change_ticket_status(request, ticket, 'For Requester Confirmation', 'Completion approved by authorized officer.')
        elif action in {'approve_replacement', 'authorize_repair', 'request_inspection'} and ticket.status == 'Recommended for Replacement':
            justification = request.POST.get('replacement_justification', '').strip()
            if not justification:
                decision_error = 'A documented justification is required for the replacement decision.'
            else:
                decisions = {
                    'approve_replacement': ('APPROVED', 'Replacement Approved', 'Replacement approved by the responsible officer.'),
                    'authorize_repair': ('REPAIR', 'Repair Ongoing', 'Repair authorized instead of replacement.'),
                    'request_inspection': ('MORE_INFO', 'Inspection Ongoing', 'Additional inspection requested before replacement decision.'),
                }
                decision, next_status, note = decisions[action]
                ticket.replacement_decision = decision
                ticket.replacement_justification = justification
                ticket.replacement_decided_at = timezone.now()
                ticket.replacement_decided_by = request.user
                ticket.save(update_fields=['replacement_decision', 'replacement_justification', 'replacement_decided_at', 'replacement_decided_by', 'updated_at'])
                if work_order and decision in {'REPAIR', 'MORE_INFO'}:
                    work_order.status = 'Repair Ongoing' if decision == 'REPAIR' else 'Inspection Ongoing'
                    work_order.save(update_fields=['status', 'updated_at'])
                    Notification.objects.create(user=work_order.technician.user, message=f'{ticket.ticket_number}: {note}', url=f'/technician/work-orders/{work_order.number}/')
                if decision == 'APPROVED':
                    for custodian in Group.objects.get_or_create(name=ROLES['PROPERTY_CUSTODIAN'])[0].user_set.filter(is_active=True):
                        Notification.objects.create(user=custodian, message=f'{ticket.ticket_number}: asset replacement approved for review.', url='/property/assets/')
                change_ticket_status(request, ticket, next_status, f'{note} {justification}')
                audit(request, 'REPLACEMENT_DECISION', ticket, {'decision': decision, 'justification': justification})
                return redirect('core:officer_ticket_review', ticket_number=ticket.ticket_number)
        elif action == 'request_rework' and ticket.status == 'Completed' and work_order:
            remarks = request.POST.get('rework_remarks', '').strip()
            if not remarks:
                decision_error = 'Explain what must be corrected before returning the work order.'
            else:
                work_order.status = 'Repair Ongoing'
                work_order.save(update_fields=['status', 'updated_at'])
                change_ticket_status(request, ticket, 'Repair Ongoing', f'Officer requested rework: {remarks}')
                Notification.objects.create(user=work_order.technician.user, message=f'Rework requested for {work_order.number}: {remarks}', url=f'/technician/work-orders/{work_order.number}/')
                audit(request, 'WORK_ORDER_REWORK_REQUESTED', work_order, {'remarks': remarks})
                return redirect('core:officer_ticket_review', ticket_number=ticket.ticket_number)
        if action != 'review':
            if not decision_error:
                return redirect('core:officer_ticket_review', ticket_number=ticket.ticket_number)
    return render(request, 'core/officer_review.html', {'ticket': ticket, 'review_form': review_form, 'assignment_form': assignment_form, 'priority_score': priority_score, 'ai_analysis': ai_analysis, 'work_order': work_order, 'decision_error': decision_error})


@role_required(ROLES['FACILITY_TECHNICIAN'], ROLES['MIS_TECHNICIAN'])
def technician_dashboard(request):
    profile = get_object_or_404(TechnicianProfile, user=request.user)
    work_orders = profile.work_orders.filter(ticket__route_type=profile.technician_type).select_related('ticket', 'ticket__asset')
    total = work_orders.count()
    completed = work_orders.filter(status='Completed').count()
    active = work_orders.filter(status__in=('Accepted', 'Inspection Ongoing', 'Repair Ongoing', 'Waiting for Materials')).count()
    new = work_orders.filter(status='Assigned').count()
    blocked = work_orders.filter(status__in=('Waiting for Materials', 'Returned', 'Rejected')).count()
    status_breakdown = list(work_orders.values('status').annotate(value=Count('id')).order_by('-value'))
    max_status = max((item['value'] for item in status_breakdown), default=1)
    for item in status_breakdown:
        item['label'] = item['status']
        item['percent'] = round(item['value'] / max_status * 100)
    return render(request, 'core/workorder_list.html', {
        'work_orders': work_orders, 'total_count': total, 'completed_count': completed,
        'active_count': active, 'new_count': new, 'blocked_count': blocked,
        'completion_rate': round(completed / total * 100) if total else 0,
        'status_breakdown': status_breakdown,
    })


@role_required(ROLES['FACILITY_TECHNICIAN'], ROLES['MIS_TECHNICIAN'])
def technician_work_order(request, work_order_number):
    profile = get_object_or_404(TechnicianProfile, user=request.user)
    work_order = get_object_or_404(WorkOrder.objects.select_related('ticket', 'ticket__asset'), number=work_order_number, technician=profile)
    if work_order.ticket.route_type != profile.technician_type:
        raise PermissionDenied('Technician type does not match this work order route.')
    form = WorkOrderUpdateForm(request.POST or None, request.FILES or None, instance=work_order)
    workflow_error = None
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'reject':
            reason = request.POST.get('rejection_reason', '').strip()
            if work_order.status != 'Assigned':
                workflow_error = 'Only a newly assigned work order can be rejected.'
            elif not reason:
                workflow_error = 'A rejection reason is required.'
            else:
                work_order.status, work_order.rejection_reason = 'Rejected', reason
                work_order.save(update_fields=['status', 'rejection_reason', 'updated_at'])
                change_ticket_status(request, work_order.ticket, 'Under Review', reason)
                audit(request, 'WORK_ORDER_REJECTED', work_order, {'reason': reason})
                return redirect('core:technician_work_order', work_order_number=work_order.number)
        else:
            transitions = {
                'accept': ({'Assigned'}, 'Accepted', 'Accepted'),
                'inspect': ({'Accepted'}, 'Inspection Ongoing', 'Inspection Ongoing'),
                'repair': ({'Inspection Ongoing', 'Waiting for Materials'}, 'Repair Ongoing', 'Repair Ongoing'),
                'wait_materials': ({'Inspection Ongoing', 'Repair Ongoing'}, 'Waiting for Materials', 'Waiting for Materials'),
                'recommend_replacement': ({'Inspection Ongoing', 'Repair Ongoing'}, 'Recommended for Replacement', 'Recommended for Replacement'),
                'escalate': ({'Accepted', 'Inspection Ongoing', 'Repair Ongoing', 'Waiting for Materials'}, 'Escalated', 'Escalated'),
                'complete': ({'Repair Ongoing'}, 'Completed', 'Completed'),
            }
            transition = transitions.get(action)
            if not transition:
                workflow_error = 'Unsupported work-order action.'
            elif work_order.status not in transition[0]:
                workflow_error = f'This action is not available while the work order is {work_order.status}.'
            elif form.is_valid():
                if action == 'complete' and not form.cleaned_data.get('completion_summary', '').strip():
                    form.add_error('completion_summary', 'Enter a completion summary before marking this work complete.')
                elif action in {'recommend_replacement', 'escalate'} and not form.cleaned_data.get('findings', '').strip():
                    form.add_error('findings', 'Record technical findings before making this recommendation.')
                else:
                    form.save()
                    _, work_status, ticket_status = transition
                    work_order.status = work_status
                    update_fields = ['status', 'updated_at']
                    if action == 'inspect' and not work_order.inspection_started_at:
                        work_order.inspection_started_at = timezone.now(); update_fields.append('inspection_started_at')
                    if action == 'repair' and not work_order.repair_started_at:
                        work_order.repair_started_at = timezone.now(); update_fields.append('repair_started_at')
                    if action == 'complete':
                        work_order.completed_at = timezone.now(); update_fields.append('completed_at')
                    work_order.save(update_fields=update_fields)
                    change_ticket_status(request, work_order.ticket, ticket_status, f'Work order {work_status.lower()}.')
                    audit(request, 'WORK_ORDER_UPDATED', work_order, {'status': work_status, 'action': action})
                    return redirect('core:technician_work_order', work_order_number=work_order.number)
    return render(request, 'core/workorder_detail.html', {'work_order': work_order, 'form': form, 'workflow_error': workflow_error})


@login_required
def work_order_completion_evidence(request, work_order_number):
    work_order = get_object_or_404(WorkOrder.objects.select_related('ticket'), number=work_order_number)
    if not _can_view_ticket(request.user, work_order.ticket):
        raise PermissionDenied('You are not authorized to view completion evidence for this work order.')
    if not work_order.completion_evidence:
        raise Http404('No completion evidence is attached.')
    content_type = mimetypes.guess_type(work_order.completion_evidence.name)[0] or 'application/octet-stream'
    response = FileResponse(work_order.completion_evidence.open('rb'), content_type=content_type)
    response['Content-Disposition'] = 'inline'
    response['X-Content-Type-Options'] = 'nosniff'
    response['Cache-Control'] = 'private, no-store, max-age=0'
    return response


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


@login_required
def dev_screens(request):
    return render(request, 'core/dev_screens.html', {'screens': []})


def permission_denied(request, exception=None):
    return render(request, 'core/permission_denied.html', status=403)
