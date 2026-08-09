from django.contrib import admin
from .models import TechnicianProfile, WorkOrder


@admin.register(TechnicianProfile)
class TechnicianProfileAdmin(admin.ModelAdmin):
    list_display = ('name', 'technician_type', 'office', 'skills', 'available')
    list_filter = ('technician_type', 'available')


@admin.register(WorkOrder)
class WorkOrderAdmin(admin.ModelAdmin):
    list_display = ('number', 'ticket', 'technician', 'status', 'assigned_at')
    list_filter = ('status',)
