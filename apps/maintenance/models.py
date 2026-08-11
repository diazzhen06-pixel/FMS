from django.conf import settings
from django.db import models
from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.accounts.models import Office
from apps.assets.models import Asset


class IssueCategory(models.Model):
    name = models.CharField(max_length=120, unique=True)
    route_type = models.CharField(max_length=20, choices=[('FACILITY', 'Facility'), ('IT', 'IT')])
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f'{self.name} ({self.get_route_type_display()})'


class MaintenanceTicket(models.Model):
    STATUS_CHOICES = [(v, v) for v in ('Draft', 'Submitted', 'Awaiting Asset Verification', 'Asset Verified', 'Under Review', 'Assigned', 'Accepted', 'Inspection Ongoing', 'Repair Ongoing', 'Waiting for Materials', 'Recommended for Replacement', 'Replacement Approved', 'Completed', 'For Requester Confirmation', 'Closed', 'Reopened', 'Reassigned', 'Escalated', 'Rejected', 'Cancelled')]
    LEVEL_CHOICES = [(v, v) for v in ('Low', 'Medium', 'High', 'Critical')]
    IMPACT_CHOICES = [(v, v) for v in ('None', 'Limited', 'Partial Disruption', 'Full Disruption')]
    REPORT_TYPE_CHOICES = [('REGISTERED', 'Search Registered Asset'), ('UNREGISTERED', 'Asset Not Registered'), ('LOCATION', 'Location-Based Concern')]

    ticket_number = models.CharField(max_length=64, unique=True, blank=True)
    requester = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT, related_name='requested_tickets')
    asset = models.ForeignKey(Asset, null=True, on_delete=models.PROTECT, related_name='tickets')
    report_type = models.CharField(max_length=20, choices=REPORT_TYPE_CHOICES, default='REGISTERED')
    issue_category = models.ForeignKey(IssueCategory, null=True, on_delete=models.PROTECT, related_name='tickets')
    temporary_asset_name = models.CharField(max_length=160, blank=True)
    building = models.CharField(max_length=120, blank=True)
    floor = models.CharField(max_length=80, blank=True)
    room_or_area = models.CharField(max_length=120, blank=True)
    description = models.TextField()
    date_observed = models.DateField(default=timezone.localdate)
    requester_urgency = models.CharField(max_length=20, choices=LEVEL_CHOICES, default='Medium')
    operational_impact = models.CharField(max_length=30, choices=IMPACT_CHOICES, default='Limited')
    users_affected = models.PositiveIntegerField(default=1)
    safety_concern = models.TextField(blank=True)
    category = models.CharField(max_length=120, blank=True)
    route_type = models.CharField(max_length=20, choices=[('FACILITY', 'Facility'), ('IT', 'IT')], default='FACILITY', editable=False)
    responsible_office = models.ForeignKey(Office, null=True, blank=True, on_delete=models.SET_NULL, related_name='tickets')
    severity = models.CharField(max_length=20, choices=LEVEL_CHOICES, blank=True)
    priority = models.CharField(max_length=20, choices=LEVEL_CHOICES, blank=True)
    officer_remarks = models.TextField(blank=True)
    replacement_decision = models.CharField(max_length=20, choices=[('APPROVED', 'Replacement Approved'), ('REPAIR', 'Continue Repair'), ('MORE_INFO', 'Additional Inspection Required')], blank=True)
    replacement_justification = models.TextField(blank=True)
    replacement_decided_at = models.DateTimeField(null=True, blank=True)
    replacement_decided_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='replacement_decisions')
    status = models.CharField(max_length=40, choices=STATUS_CHOICES, default='Submitted')
    evidence = models.ImageField(upload_to='tickets/', blank=True)
    reported_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        if self.issue_category_id:
            self.route_type = self.issue_category.route_type
            self.category = self.issue_category.name
        elif self.asset_id:
            self.route_type = self.asset.category.route_type if self.asset.category_id else 'FACILITY'
            self.responsible_office = self.asset.responsible_office
            if not self.category:
                self.category = self.asset.category.name if self.asset.category_id else 'General Facility'
        if not self.ticket_number:
            year = timezone.localdate().year
            last = MaintenanceTicket.objects.filter(ticket_number__startswith=f'MT-{year}-').order_by('-ticket_number').first()
            sequence = int(last.ticket_number.rsplit('-', 1)[1]) + 1 if last else 1
            self.ticket_number = f'MT-{year}-{sequence:06d}'
        super().save(*args, **kwargs)

    def clean(self):
        if self.report_type == 'REGISTERED' and not self.asset_id:
            raise ValidationError({'asset': 'Select a registered asset or choose another reporting option.'})
        if self.report_type != 'REGISTERED' and not self.temporary_asset_name and self.report_type != 'LOCATION':
            raise ValidationError({'temporary_asset_name': 'Enter a temporary asset name.'})
        if self.report_type in {'UNREGISTERED', 'LOCATION'} and not self.building:
            raise ValidationError({'building': 'Building is required for unregistered and location-based concerns.'})

    def priority_suggestion(self):
        safety = 4 if self.safety_concern.strip() else 0
        impact = {'None': 0, 'Limited': 1, 'Partial Disruption': 3, 'Full Disruption': 4}.get(self.operational_impact, 0)
        urgency = {'Low': 1, 'Medium': 2, 'High': 3, 'Critical': 4}.get(self.requester_urgency, 0)
        users = 1 if self.users_affected <= 5 else 2 if self.users_affected <= 20 else 3 if self.users_affected <= 50 else 4
        criticality = {'Low': 1, 'Medium': 2, 'High': 3, 'Critical': 4}.get(self.asset.criticality, 1) if self.asset_id else 1
        downtime = 4 if self.operational_impact == 'Full Disruption' else 2 if self.operational_impact == 'Partial Disruption' else 0
        total = safety + impact + urgency + users + criticality + downtime
        suggested = 'Critical' if total >= 20 else 'High' if total >= 14 else 'Medium' if total >= 8 else 'Low'
        return {'safety': safety, 'impact': impact, 'urgency': urgency, 'users': users, 'criticality': criticality, 'downtime': downtime, 'total': total, 'suggested': suggested}

    def __str__(self):
        return self.ticket_number


class TicketStatusHistory(models.Model):
    ticket = models.ForeignKey(MaintenanceTicket, on_delete=models.CASCADE, related_name='status_history')
    previous_status = models.CharField(max_length=40, blank=True)
    new_status = models.CharField(max_length=40)
    remarks = models.TextField(blank=True)
    changed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    changed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('-changed_at',)
