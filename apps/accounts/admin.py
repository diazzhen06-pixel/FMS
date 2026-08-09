from django import forms
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.admin import GroupAdmin
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import Group

from .models import CustomUser, Department, Office


class FMSUserCreationForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = CustomUser
        fields = ('username', 'institutional_id', 'first_name', 'last_name', 'email', 'department', 'office', 'phone_number', 'groups')

    def clean_groups(self):
        groups = self.cleaned_data.get('groups')
        if not groups:
            raise forms.ValidationError('Assign at least one FMS role before creating the account.')
        return groups


@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):
    add_form = FMSUserCreationForm
    fieldsets = UserAdmin.fieldsets + (('FMS profile', {'fields': ('institutional_id', 'department', 'office', 'phone_number')}),)
    add_fieldsets = (
        (None, {'fields': ('username', 'password1', 'password2')}),
        ('Identity', {'fields': ('institutional_id', 'first_name', 'last_name', 'email', 'department', 'office', 'phone_number')}),
        ('Required FMS access', {'fields': ('groups',), 'description': 'Assign one or more roles. Users without a role cannot enter a dashboard.'}),
    )
    list_display = ('username', 'email', 'first_name', 'last_name', 'department', 'office', 'is_active')
    list_filter = UserAdmin.list_filter + ('department', 'office', 'groups')


admin.site.register(Department)
admin.site.register(Office)


ESSENTIAL_ROLES = {
    'System Administrator', 'Requester', 'Property Custodian',
    'Maintenance Officer', 'MIS Administrator', 'Facility Technician',
    'MIS Technician', 'Management Viewer', 'Auditor',
}


class ProtectedRoleAdmin(GroupAdmin):
    def has_delete_permission(self, request, obj=None):
        if obj and obj.name in ESSENTIAL_ROLES:
            return False
        return super().has_delete_permission(request, obj)

    def get_actions(self, request):
        actions = super().get_actions(request)
        actions.pop('delete_selected', None)
        return actions


admin.site.unregister(Group)
admin.site.register(Group, ProtectedRoleAdmin)

admin.site.site_header = 'RMMC-MI Facility Maintenance System'
admin.site.site_title = 'RMMC-MI FMS Administration'
admin.site.index_title = 'System Administration'
