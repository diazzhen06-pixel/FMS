from functools import wraps

from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied


ROLES = {
    'SYSTEM_ADMIN': 'System Administrator',
    'REQUESTER': 'Requester',
    'PROPERTY_CUSTODIAN': 'Property Custodian',
    'MAINTENANCE_OFFICER': 'Maintenance Officer',
    'MIS_ADMINISTRATOR': 'MIS Administrator',
    'FACILITY_TECHNICIAN': 'Facility Technician',
    'MIS_TECHNICIAN': 'MIS Technician',
    'MANAGEMENT_VIEWER': 'Management Viewer',
    'AUDITOR': 'Auditor',
}


def role_required(*roles):
    def decorator(view):
        @wraps(view)
        def wrapped(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect_to_login(request.get_full_path())
            if not request.user.has_role(*roles):
                raise PermissionDenied('Your assigned role does not permit this action.')
            return view(request, *args, **kwargs)
        return wrapped
    return decorator


def dashboard_for(user):
    if user.is_superuser or user.has_role(ROLES['SYSTEM_ADMIN']):
        return '/system/dashboard/'
    role_routes = (
        (ROLES['PROPERTY_CUSTODIAN'], '/property/dashboard/'),
        (ROLES['MAINTENANCE_OFFICER'], '/officer/dashboard/'),
        (ROLES['MIS_ADMINISTRATOR'], '/officer/dashboard/'),
        (ROLES['FACILITY_TECHNICIAN'], '/technician/dashboard/'),
        (ROLES['MIS_TECHNICIAN'], '/technician/dashboard/'),
        (ROLES['REQUESTER'], '/requester/dashboard/'),
    )
    for role, route in role_routes:
        if user.has_role(role):
            return route
    return '/access-pending/'
