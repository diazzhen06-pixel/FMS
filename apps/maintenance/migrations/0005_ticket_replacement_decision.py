from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [('maintenance', '0004_seed_issue_categories'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.AddField(model_name='maintenanceticket', name='replacement_decision', field=models.CharField(blank=True, choices=[('APPROVED','Replacement Approved'),('REPAIR','Continue Repair'),('MORE_INFO','Additional Inspection Required')], max_length=20)),
        migrations.AddField(model_name='maintenanceticket', name='replacement_justification', field=models.TextField(blank=True)),
        migrations.AddField(model_name='maintenanceticket', name='replacement_decided_at', field=models.DateTimeField(blank=True, null=True)),
        migrations.AddField(model_name='maintenanceticket', name='replacement_decided_by', field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='replacement_decisions', to=settings.AUTH_USER_MODEL)),
        migrations.AlterField(model_name='maintenanceticket', name='status', field=models.CharField(choices=[(v,v) for v in ('Draft','Submitted','Awaiting Asset Verification','Asset Verified','Under Review','Assigned','Accepted','Inspection Ongoing','Repair Ongoing','Waiting for Materials','Recommended for Replacement','Replacement Approved','Completed','For Requester Confirmation','Closed','Reopened','Reassigned','Escalated','Rejected','Cancelled')], default='Submitted', max_length=40)),
    ]
