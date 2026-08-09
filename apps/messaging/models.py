from django.conf import settings
from django.db import models

from apps.maintenance.models import MaintenanceTicket


class TicketMessage(models.Model):
    ticket = models.ForeignKey(MaintenanceTicket, on_delete=models.CASCADE, related_name='messages')
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name='ticket_messages')
    text = models.TextField(blank=True)
    attachment = models.FileField(upload_to='ticket_messages/', blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('created_at',)

    def __str__(self):
        return f'{self.ticket.ticket_number} - {self.sender or "System"}'
