from django.contrib import admin
from .models import Asset, AssetCategory


@admin.register(Asset)
class AssetAdmin(admin.ModelAdmin):
    list_display = ('code', 'name', 'category', 'condition', 'status', 'responsible_office')
    list_filter = ('category', 'condition', 'status', 'criticality')
    search_fields = ('code', 'name', 'serial_number')
    readonly_fields = ('qr_token',)


admin.site.register(AssetCategory)
