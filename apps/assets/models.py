import secrets

from django.db import models
from django.utils import timezone

from apps.accounts.models import Department, Office


class AssetCategory(models.Model):
    name = models.CharField(max_length=120, unique=True)
    route_type = models.CharField(max_length=20, choices=[('FACILITY', 'Facility'), ('IT', 'IT')], default='FACILITY')
    description = models.TextField(blank=True)

    def __str__(self):
        return self.name


class Asset(models.Model):
    CONDITION_CHOICES = [(v, v) for v in ('Good', 'Fair', 'Poor', 'Critical')]
    STATUS_CHOICES = [(v, v) for v in ('Active', 'Under Maintenance', 'Retired')]
    CRITICALITY_CHOICES = [(v, v) for v in ('Low', 'Medium', 'High', 'Critical')]

    name = models.CharField(max_length=160)
    code = models.CharField(max_length=80, unique=True)
    category = models.ForeignKey(AssetCategory, null=True, on_delete=models.PROTECT, related_name='assets')
    description = models.TextField(blank=True)
    department = models.ForeignKey(Department, null=True, blank=True, on_delete=models.SET_NULL, related_name='assets')
    responsible_office = models.ForeignKey(Office, null=True, blank=True, on_delete=models.SET_NULL, related_name='assets')
    building = models.CharField(max_length=120, blank=True)
    floor = models.CharField(max_length=80, blank=True)
    room = models.CharField(max_length=120, blank=True)
    brand = models.CharField(max_length=100, blank=True)
    model = models.CharField(max_length=100, blank=True)
    serial_number = models.CharField(max_length=120, blank=True, unique=True, null=True)
    acquisition_date = models.DateField(null=True, blank=True)
    installation_date = models.DateField(null=True, blank=True)
    expected_service_life_years = models.PositiveSmallIntegerField(null=True, blank=True)
    warranty_expiration = models.DateField(null=True, blank=True)
    condition = models.CharField(max_length=20, choices=CONDITION_CHOICES, default='Good')
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='Active')
    criticality = models.CharField(max_length=20, choices=CRITICALITY_CHOICES, default='Medium')
    photo = models.ImageField(upload_to='assets/', blank=True)
    qr_token = models.CharField(max_length=64, unique=True, editable=False, blank=True)
    qr_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        if not self.qr_token:
            self.qr_token = secrets.token_urlsafe(32)
        super().save(*args, **kwargs)

    @property
    def location(self):
        return ', '.join(filter(None, [self.building, self.floor, self.room]))

    def __str__(self):
        return f'{self.code} - {self.name}'
