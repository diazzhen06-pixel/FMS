from .rbac import ROLES


def rbac(request):
    user = request.user
    if not user.is_authenticated:
        return {'rbac': {}}
    return {'rbac': {
        'requester': user.has_role(ROLES['REQUESTER']),
        'property': user.has_role(ROLES['PROPERTY_CUSTODIAN']),
        'officer': user.has_role(ROLES['MAINTENANCE_OFFICER'], ROLES['MIS_ADMINISTRATOR']),
        'technician': user.has_role(ROLES['FACILITY_TECHNICIAN'], ROLES['MIS_TECHNICIAN']),
        'admin': user.is_superuser or user.has_role(ROLES['SYSTEM_ADMIN']),
    }}
