from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('technicians', '0002_remove_technicianprofile_name_and_more')]
    operations = [
        migrations.AddField(model_name='workorder', name='completion_evidence', field=models.ImageField(blank=True, upload_to='work_orders/completion/')),
        migrations.AddField(model_name='workorder', name='inspection_started_at', field=models.DateTimeField(blank=True, null=True)),
        migrations.AddField(model_name='workorder', name='repair_started_at', field=models.DateTimeField(blank=True, null=True)),
        migrations.AddField(model_name='workorder', name='completed_at', field=models.DateTimeField(blank=True, null=True)),
        migrations.AlterField(model_name='workorder', name='status', field=models.CharField(choices=[('Assigned','Assigned'),('Accepted','Accepted'),('Rejected','Rejected'),('Inspection Ongoing','Inspection Ongoing'),('Repair Ongoing','Repair Ongoing'),('Waiting for Materials','Waiting for Materials'),('Recommended for Replacement','Recommended for Replacement'),('Escalated','Escalated'),('Completed','Completed'),('Returned','Returned')], default='Assigned', max_length=40)),
    ]
