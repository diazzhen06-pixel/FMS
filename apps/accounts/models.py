from django.contrib.auth.models import AbstractUser
from django.db import models


class Department(models.Model):
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)

    def __str__(self):
        return self.name


class Office(models.Model):
    name = models.CharField(max_length=120, unique=True)
    department = models.ForeignKey(Department, on_delete=models.CASCADE, related_name='offices')
    office_type = models.CharField(max_length=20, choices=[('FACILITY', 'Facility'), ('IT', 'IT'), ('OTHER', 'Other')], default='OTHER')

    def __str__(self):
        return self.name


class CustomUser(AbstractUser):
    institutional_id = models.CharField(max_length=50, blank=True, unique=True, null=True)
    department = models.ForeignKey(Department, null=True, blank=True, on_delete=models.SET_NULL, related_name='users')
    office = models.ForeignKey(Office, null=True, blank=True, on_delete=models.SET_NULL, related_name='users')
    phone_number = models.CharField(max_length=24, blank=True)

    class Meta:
        verbose_name = 'User'
        verbose_name_plural = 'Users'

    @property
    def role_codes(self):
        return set(self.groups.values_list('name', flat=True))

    def has_role(self, *roles):
        # Django superuser status grants technical administration permissions,
        # not operational maintenance roles. Operational access must always be
        # assigned explicitly to preserve separation of duties.
        return self.groups.filter(name__in=roles).exists()
