from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.test import override_settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import Department, Office
from apps.assets.models import Asset, AssetCategory
from apps.maintenance.models import IssueCategory, MaintenanceTicket
from apps.messaging.models import TicketMessage
from apps.technicians.models import TechnicianProfile, WorkOrder
import tempfile


class EmptyDashboardTests(TestCase):
    def test_system_dashboard_handles_roles_without_assigned_users(self):
        administrator = get_user_model().objects.create_superuser('empty-admin', password='testpass123')
        self.client.force_login(administrator)

        response = self.client.get(reverse('core:system_admin_dashboard'))

        self.assertEqual(response.status_code, 200)
        self.assertTrue(all(item['percent'] == 0 for item in response.context['role_counts']))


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

    def test_ticket_evidence_is_restricted_to_authorized_participants(self):
        image = SimpleUploadedFile('evidence.png', b'\x89PNG\r\n\x1a\n', content_type='image/png')
        with tempfile.TemporaryDirectory() as media_root, override_settings(MEDIA_ROOT=media_root):
            self.ticket.evidence.save('evidence.png', image, save=True)
            url = reverse('core:ticket_evidence', args=[self.ticket.ticket_number])
            self.client.force_login(self.requester)
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response['X-Content-Type-Options'], 'nosniff')
            b''.join(response.streaming_content)
            self.client.force_login(self.other_requester)
            self.assertEqual(self.client.get(url).status_code, 403)
            self.client.force_login(self.officer)
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200)
            b''.join(response.streaming_content)

    def test_requester_cannot_open_officer_queue(self):
        self.client.force_login(self.requester)
        self.assertEqual(self.client.get(reverse('core:officer_dashboard')).status_code, 403)

    def test_protected_dashboard_redirects_anonymous_user_to_login(self):
        response = self.client.get(reverse('core:requester_dashboard'))
        self.assertRedirects(response, '/login/?next=/requester/dashboard/')

    def test_logout_is_post_only_and_clears_authenticated_session(self):
        self.client.force_login(self.requester)
        self.assertEqual(self.client.get(reverse('core:logout')).status_code, 405)
        response = self.client.post(reverse('core:logout'))
        self.assertRedirects(response, '/login/?signed_out=1')
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_expired_idle_session_is_rejected(self):
        self.client.force_login(self.requester)
        session = self.client.session
        session['last_activity'] = int(timezone.now().timestamp()) - 1900
        session.save()
        response = self.client.get(reverse('core:requester_dashboard'))
        self.assertRedirects(response, '/login/?expired=1')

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

    def test_ai_triage_is_advisory_and_override_requires_reason(self):
        self.ticket.requester_urgency = 'Critical'
        self.ticket.operational_impact = 'Full Disruption'
        self.ticket.safety_concern = 'Exposed wire is sparking.'
        self.ticket.save()
        self.client.force_login(self.officer)
        url = reverse('core:officer_ticket_review', args=[self.ticket.ticket_number])
        response = self.client.post(url, {
            'action': 'review', 'category': self.ticket.category,
            'severity': 'Low', 'priority': 'Low', 'officer_remarks': '',
        })
        self.ticket.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        self.assertNotEqual(self.ticket.priority, 'Low')
        self.assertContains(response, 'Explain why the official priority differs')

        response = self.client.post(url, {
            'action': 'review', 'category': self.ticket.category,
            'severity': 'Low', 'priority': 'Low',
            'officer_remarks': 'The area has been isolated and power disconnected.',
        })
        self.ticket.refresh_from_db()
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.ticket.priority, 'Low')

    def test_officer_documents_replacement_decision(self):
        order = WorkOrder.objects.create(ticket=self.ticket, technician=self.technician, assigned_by=self.officer, status='Recommended for Replacement', findings='Severe corrosion')
        self.ticket.status = 'Recommended for Replacement'
        self.ticket.save()
        self.client.force_login(self.officer)
        url = reverse('core:officer_ticket_review', args=[self.ticket.ticket_number])
        response = self.client.post(url, {'action': 'approve_replacement', 'replacement_justification': 'Repeated failure and unsafe corrosion.'})
        self.ticket.refresh_from_db()
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.ticket.status, 'Replacement Approved')
        self.assertEqual(self.ticket.replacement_decision, 'APPROVED')
        self.assertEqual(self.ticket.replacement_decided_by, self.officer)

    def test_technician_only_sees_own_work_order(self):
        order = WorkOrder.objects.create(ticket=self.ticket, technician=self.technician, assigned_by=self.officer)
        self.client.force_login(self.technician_user)
        self.assertEqual(self.client.get(reverse('core:technician_work_order', args=[order.number])).status_code, 200)
        self.client.force_login(self.requester)
        self.assertEqual(self.client.get(reverse('core:technician_work_order', args=[order.number])).status_code, 403)

    def test_technician_workflow_enforces_ordered_transitions(self):
        order = WorkOrder.objects.create(ticket=self.ticket, technician=self.technician, assigned_by=self.officer)
        self.client.force_login(self.technician_user)
        url = reverse('core:technician_work_order', args=[order.number])
        self.assertEqual(self.client.post(url, {'action': 'accept'}).status_code, 302)
        order.refresh_from_db()
        self.assertEqual(order.status, 'Accepted')
        self.assertEqual(self.client.post(url, {'action': 'inspect', 'findings': 'Cracked connector'}).status_code, 302)
        order.refresh_from_db()
        self.assertEqual(order.status, 'Inspection Ongoing')
        self.assertIsNotNone(order.inspection_started_at)
        response = self.client.post(url, {'action': 'complete', 'completion_summary': 'Attempted early completion'})
        order.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(order.status, 'Inspection Ongoing')
        self.assertContains(response, 'This action is not available')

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

    def test_property_custodian_can_manage_asset_qr_lifecycle(self):
        User = get_user_model()
        custodian = User.objects.create_user('qr-custodian', password='testpass123')
        custodian.groups.add(Group.objects.get(name='Property Custodian'))
        self.client.force_login(custodian)
        label_url = reverse('core:property_asset_qr_label', args=[self.asset.pk])
        self.assertEqual(self.client.get(label_url).status_code, 200)
        image = self.client.get(reverse('core:property_asset_qr_image', args=[self.asset.pk]))
        self.assertEqual(image.status_code, 200)
        self.assertEqual(image['Content-Type'], 'image/svg+xml')
        old_token = self.asset.qr_token
        response = self.client.post(reverse('core:property_asset_qr_action', args=[self.asset.pk]), {'action': 'replace'})
        self.asset.refresh_from_db()
        self.assertRedirects(response, label_url)
        self.assertNotEqual(self.asset.qr_token, old_token)
        self.assertTrue(self.asset.qr_active)

    def test_qr_management_is_custodian_only_and_searchable(self):
        User = get_user_model()
        custodian = User.objects.create_user('qr-manager', password='testpass123')
        custodian.groups.add(Group.objects.get(name='Property Custodian'))
        url = reverse('core:property_qr_management')
        self.client.force_login(self.requester)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.client.force_login(custodian)
        response = self.client.get(url, {'q': 'ASSET-001', 'status': 'active'})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.asset.code)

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

    def test_requester_ticket_has_docked_conversation_and_can_send(self):
        self.client.force_login(self.requester)
        url = reverse('core:requester_ticket_details', args=[self.ticket.ticket_number])

        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'ticket-chat-launcher')
        self.assertContains(response, 'Open full conversation')

        response = self.client.post(url, {
            'action': 'send_message',
            'text': 'Is there an update on this repair?',
        })
        self.assertRedirects(
            response,
            f'{url}?chat=open#ticket-chat',
            fetch_redirect_response=False,
        )
        self.assertTrue(TicketMessage.objects.filter(
            ticket=self.ticket,
            sender=self.requester,
            text='Is there an update on this repair?',
        ).exists())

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
