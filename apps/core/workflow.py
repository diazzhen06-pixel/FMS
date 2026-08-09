from django.db import transaction

from apps.audit_logs.models import AuditLog
from apps.maintenance.models import TicketStatusHistory
from apps.notifications.models import Notification


def audit(request, action, obj, details=None):
    AuditLog.objects.create(
        user=request.user if request.user.is_authenticated else None,
        action=action,
        module=obj._meta.app_label,
        record_type=obj._meta.model_name,
        record_id=str(obj.pk),
        details=details or {},
        ip_address=request.META.get('REMOTE_ADDR'),
    )


@transaction.atomic
def change_ticket_status(request, ticket, new_status, remarks=''):
    previous = ticket.status
    ticket.status = new_status
    ticket.save(update_fields=['status', 'updated_at'])
    TicketStatusHistory.objects.create(ticket=ticket, previous_status=previous, new_status=new_status, remarks=remarks, changed_by=request.user)
    Notification.objects.create(user=ticket.requester, message=f'{ticket.ticket_number} is now {new_status}.', url=f'/requester/tickets/{ticket.ticket_number}/')
    audit(request, 'STATUS_CHANGED', ticket, {'from': previous, 'to': new_status, 'remarks': remarks})
