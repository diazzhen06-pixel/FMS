from django.db import migrations


CATEGORIES = (
    ('Plumbing', 'FACILITY'), ('Electrical', 'FACILITY'),
    ('Carpentry', 'FACILITY'), ('Furniture', 'FACILITY'),
    ('Air-Conditioning', 'FACILITY'), ('Doors and Windows', 'FACILITY'),
    ('General Facility', 'FACILITY'), ('Computer Hardware', 'IT'),
    ('Software', 'IT'), ('Network Connectivity', 'IT'),
    ('Printer', 'IT'), ('Projector', 'IT'), ('Server', 'IT'),
    ('Computer Laboratory Equipment', 'IT'),
)


def seed_categories(apps, schema_editor):
    IssueCategory = apps.get_model('maintenance', 'IssueCategory')
    for name, route_type in CATEGORIES:
        IssueCategory.objects.get_or_create(name=name, defaults={'route_type': route_type})


class Migration(migrations.Migration):
    dependencies = [('maintenance', '0003_issuecategory_maintenanceticket_building_and_more')]
    operations = [migrations.RunPython(seed_categories, migrations.RunPython.noop)]
