from django.conf import settings
from django.db import models

from apps.accounts.models import Office
from apps.maintenance.models import MaintenanceTicket


class TechnicianProfile(models.Model):
    TYPE_CHOICES = [('FACILITY', 'Facility Technician'), ('IT', 'MIS Technician')]
    user = models.OneToOneField(settings.AUTH_USER_MODEL, null=True, on_delete=models.CASCADE, related_name='technician_profile')
    technician_type = models.CharField(max_length=20, choices=TYPE_CHOICES, default='FACILITY')
    office = models.ForeignKey(Office, null=True, blank=True, on_delete=models.SET_NULL)
    skills = models.CharField(max_length=255, blank=True)
    specialization = models.CharField(max_length=160, blank=True)
    available = models.BooleanField(default=True)

    @property
    def name(self):
        return (self.user.get_full_name() or self.user.username) if self.user_id else 'Unassigned technician'

    def __str__(self):
        return self.name


class WorkOrder(models.Model):
    STATUS_CHOICES = [(v, v) for v in ('Assigned', 'Accepted', 'Rejected', 'Inspection Ongoing', 'Repair Ongoing', 'Waiting for Materials', 'Recommended for Replacement', 'Escalated', 'Completed', 'Returned')]
    number = models.CharField(max_length=64, unique=True, blank=True)
    ticket = models.OneToOneField(MaintenanceTicket, on_delete=models.CASCADE, related_name='work_order')
    technician = models.ForeignKey(TechnicianProfile, on_delete=models.PROTECT, related_name='work_orders')
    assigned_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name='assigned_work_orders')
    status = models.CharField(max_length=40, choices=STATUS_CHOICES, default='Assigned')
    findings = models.TextField(blank=True)
    probable_cause = models.TextField(blank=True)
    repairability = models.CharField(max_length=60, blank=True)
    safety_risk = models.TextField(blank=True)
    repair_actions = models.TextField(blank=True)
    materials_used = models.TextField(blank=True)
    completion_summary = models.TextField(blank=True)
    rejection_reason = models.TextField(blank=True)
    completion_evidence = models.ImageField(upload_to='work_orders/completion/', blank=True)
    assigned_at = models.DateTimeField(auto_now_add=True)
    inspection_started_at = models.DateTimeField(null=True, blank=True)
    repair_started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        if not self.number:
            from django.utils import timezone
            year = timezone.localdate().year
            last = WorkOrder.objects.filter(number__startswith=f'WO-{year}-').order_by('-number').first()
            sequence = int(last.number.rsplit('-', 1)[1]) + 1 if last else 1
            self.number = f'WO-{year}-{sequence:06d}'
        super().save(*args, **kwargs)

    def __str__(self):
        return self.number
