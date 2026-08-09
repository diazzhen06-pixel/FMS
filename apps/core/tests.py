from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import Department, Office
from apps.assets.models import Asset, AssetCategory
from apps.maintenance.models import IssueCategory, MaintenanceTicket
from apps.messaging.models import TicketMessage
from apps.technicians.models import TechnicianProfile, WorkOrder


class WorkflowRBACTests(TestCase):
    def setUp(self):
        User = get_user_model()
        department = Department.objects.create(name='Administration')
        self.facility_office = Office.objects.create(name='Maintenance Office', department=department, office_type='FACILITY')
        category = AssetCategory.objects.create(name='Plumbing', route_type='FACILITY')
        self.issue_category = IssueCategory.objects.get(name='Plumbing')
        self.it_issue_category = IssueCategory.objects.get(name='Computer Hardware')
        self.asset = Asset.objects.create(name='Sink', code='ASSET-001', category=category, responsible_office=self.facility_office)
        self.requester = User.objects.create_user('requester', password='testpass123')
        self.other_requester = User.objects.create_user('other', password='testpass123')
        self.officer = User.objects.create_user('officer', password='testpass123')
        self.mis_admin = User.objects.create_user('misadmin', password='testpass123')
        self.technician_user = User.objects.create_user('technician', password='testpass123')
        self.requester.groups.add(Group.objects.get(name='Requester'))
        self.other_requester.groups.add(Group.objects.get(name='Requester'))
        self.officer.groups.add(Group.objects.get(name='Maintenance Officer'))
        self.mis_admin.groups.add(Group.objects.get(name='MIS Administrator'))
        self.technician_user.groups.add(Group.objects.get(name='Facility Technician'))
        self.technician = TechnicianProfile.objects.create(user=self.technician_user, technician_type='FACILITY', office=self.facility_office)
        self.ticket = MaintenanceTicket.objects.create(requester=self.requester, asset=self.asset, description='Water is leaking.')

    def test_requester_can_only_view_own_ticket(self):
        self.client.force_login(self.requester)
        self.assertEqual(self.client.get(reverse('core:requester_ticket_details', args=[self.ticket.ticket_number])).status_code, 200)
        self.client.force_login(self.other_requester)
        self.assertEqual(self.client.get(reverse('core:requester_ticket_details', args=[self.ticket.ticket_number])).status_code, 403)

    def test_requester_cannot_open_officer_queue(self):
        self.client.force_login(self.requester)
        self.assertEqual(self.client.get(reverse('core:officer_dashboard')).status_code, 403)

    def test_requester_submission_routes_facility_ticket(self):
        self.client.force_login(self.requester)
        response = self.client.post(reverse('core:requester_report_issue'), {
            'report_type': 'REGISTERED', 'asset': self.asset.pk, 'issue_category': self.issue_category.pk,
            'description': 'Cracked basin', 'date_observed': '2026-08-04',
            'requester_urgency': 'High', 'operational_impact': 'Partial Disruption', 'users_affected': 4,
        })
        created = MaintenanceTicket.objects.exclude(pk=self.ticket.pk).get()
        self.assertEqual(response.status_code, 302)
        self.assertEqual(created.route_type, 'FACILITY')
        self.assertEqual(created.status, 'Submitted')

    def test_officer_can_assign_matching_technician(self):
        self.client.force_login(self.officer)
        response = self.client.post(reverse('core:officer_ticket_review', args=[self.ticket.ticket_number]), {'action': 'assign', 'technician': self.technician.pk})
        self.ticket.refresh_from_db()
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.ticket.status, 'Assigned')
        self.assertTrue(WorkOrder.objects.filter(ticket=self.ticket, technician=self.technician).exists())

    def test_technician_only_sees_own_work_order(self):
        order = WorkOrder.objects.create(ticket=self.ticket, technician=self.technician, assigned_by=self.officer)
        self.client.force_login(self.technician_user)
        self.assertEqual(self.client.get(reverse('core:technician_work_order', args=[order.number])).status_code, 200)
        self.client.force_login(self.requester)
        self.assertEqual(self.client.get(reverse('core:technician_work_order', args=[order.number])).status_code, 403)

    def test_superuser_has_technical_but_not_automatic_operational_access(self):
        User = get_user_model()
        administrator = User.objects.create_superuser('sysadmin', password='testpass123')
        self.client.force_login(administrator)
        self.assertEqual(self.client.get(reverse('core:system_admin_dashboard')).status_code, 200)
        self.assertEqual(self.client.get(reverse('core:officer_dashboard')).status_code, 403)
        administrator.groups.add(Group.objects.get(name='Maintenance Officer'))
        self.assertEqual(self.client.get(reverse('core:officer_dashboard')).status_code, 200)

    def test_unregistered_asset_goes_to_property_verification(self):
        self.client.force_login(self.requester)
        response = self.client.post(reverse('core:requester_report_issue'), {
            'report_type': 'UNREGISTERED', 'issue_category': self.it_issue_category.pk,
            'temporary_asset_name': 'Unknown desktop computer', 'building': 'ITE Building',
            'floor': 'Second Floor', 'room_or_area': 'Computer Lab 2', 'description': 'Does not power on',
            'date_observed': '2026-08-04', 'requester_urgency': 'Medium',
            'operational_impact': 'Limited', 'users_affected': 1,
        })
        ticket = MaintenanceTicket.objects.exclude(pk=self.ticket.pk).get()
        self.assertEqual(response.status_code, 302)
        self.assertEqual(ticket.status, 'Awaiting Asset Verification')
        self.assertEqual(ticket.route_type, 'IT')

    def test_ticket_messages_are_participant_only_and_closed_read_only(self):
        self.client.force_login(self.requester)
        url = reverse('core:ticket_messages', args=[self.ticket.ticket_number])
        self.assertEqual(self.client.post(url, {'text': 'Please provide an update.'}).status_code, 302)
        self.assertEqual(TicketMessage.objects.filter(ticket=self.ticket).count(), 1)
        self.client.force_login(self.other_requester)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.ticket.status = 'Closed'
        self.ticket.save()
        self.client.force_login(self.requester)
        self.assertEqual(self.client.post(url, {'text': 'New message'}).status_code, 403)

    def test_officers_and_technicians_cannot_cross_facility_it_routes(self):
        it_ticket = MaintenanceTicket.objects.create(
            requester=self.requester, asset=self.asset, issue_category=self.it_issue_category,
            description='Computer will not start.',
        )
        self.client.force_login(self.officer)
        self.assertEqual(self.client.get(reverse('core:officer_ticket_review', args=[it_ticket.ticket_number])).status_code, 403)
        self.client.force_login(self.mis_admin)
        self.assertEqual(self.client.get(reverse('core:officer_ticket_review', args=[self.ticket.ticket_number])).status_code, 403)
        invalid_order = WorkOrder.objects.create(ticket=it_ticket, technician=self.technician, assigned_by=self.officer)
        self.client.force_login(self.technician_user)
        self.assertEqual(self.client.get(reverse('core:technician_work_order', args=[invalid_order.number])).status_code, 403)
