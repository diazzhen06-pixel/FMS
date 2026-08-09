from django.contrib import admin
from .models import IssueCategory, MaintenanceTicket, TicketStatusHistory


class StatusInline(admin.TabularInline):
    model = TicketStatusHistory
    extra = 0
    readonly_fields = ('previous_status', 'new_status', 'remarks', 'changed_by', 'changed_at')


@admin.register(MaintenanceTicket)
class MaintenanceTicketAdmin(admin.ModelAdmin):
    list_display = ('ticket_number', 'requester', 'asset', 'route_type', 'status', 'priority', 'reported_at')
    list_filter = ('route_type', 'status', 'priority', 'severity')
    search_fields = ('ticket_number', 'description', 'asset__code')
    inlines = (StatusInline,)


admin.site.register(TicketStatusHistory)
admin.site.register(IssueCategory)
