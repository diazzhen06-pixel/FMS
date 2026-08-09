from django.db import migrations


ROLE_NAMES = (
    'System Administrator',
    'Requester',
    'Property Custodian',
    'Maintenance Officer',
    'MIS Administrator',
    'Facility Technician',
    'MIS Technician',
    'Management Viewer',
    'Auditor',
)


def create_roles(apps, schema_editor):
    Group = apps.get_model('auth', 'Group')
    for name in ROLE_NAMES:
        Group.objects.get_or_create(name=name)


class Migration(migrations.Migration):
    dependencies = [('accounts', '0002_customuser_institutional_id_office_office_type_and_more')]
    operations = [migrations.RunPython(create_roles, migrations.RunPython.noop)]
