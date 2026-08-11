from django import forms

from apps.assets.models import Asset
from apps.maintenance.models import MaintenanceTicket
from apps.messaging.models import TicketMessage
from apps.technicians.models import TechnicianProfile, WorkOrder


class TicketForm(forms.ModelForm):
    class Meta:
        model = MaintenanceTicket
        fields = ('report_type', 'asset', 'issue_category', 'temporary_asset_name', 'building', 'floor', 'room_or_area', 'description', 'date_observed', 'requester_urgency', 'operational_impact', 'users_affected', 'safety_concern', 'evidence')
        widgets = {'date_observed': forms.DateInput(attrs={'type': 'date'}), 'description': forms.Textarea(attrs={'rows': 5})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['asset'].required = False

    def clean_evidence(self):
        upload = self.cleaned_data.get('evidence')
        if upload:
            if upload.size > 5 * 1024 * 1024:
                raise forms.ValidationError('Image must not exceed 5 MB.')
            allowed = {'image/jpeg', 'image/png', 'image/webp'}
            if getattr(upload, 'content_type', '') not in allowed:
                raise forms.ValidationError('Upload a JPG, PNG, or WebP image.')
        return upload


class AssetForm(forms.ModelForm):
    class Meta:
        model = Asset
        exclude = ('qr_token', 'qr_active', 'created_at', 'updated_at')


class OfficerReviewForm(forms.ModelForm):
    class Meta:
        model = MaintenanceTicket
        fields = ('category', 'severity', 'priority', 'officer_remarks')


class AssignmentForm(forms.Form):
    technician = forms.ModelChoiceField(queryset=TechnicianProfile.objects.none())

    def __init__(self, *args, route_type=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['technician'].queryset = TechnicianProfile.objects.filter(technician_type=route_type, available=True).select_related('user')


class WorkOrderUpdateForm(forms.ModelForm):
    class Meta:
        model = WorkOrder
        fields = ('findings', 'probable_cause', 'repairability', 'safety_risk', 'repair_actions', 'materials_used', 'completion_summary', 'completion_evidence')
        widgets = {field: forms.Textarea(attrs={'rows': 3}) for field in fields if field != 'completion_evidence'}

    def clean_completion_evidence(self):
        upload = self.cleaned_data.get('completion_evidence')
        if upload and hasattr(upload, 'size'):
            if upload.size > 5 * 1024 * 1024:
                raise forms.ValidationError('Completion image must not exceed 5 MB.')
            if getattr(upload, 'content_type', '') not in {'image/jpeg', 'image/png', 'image/webp'}:
                raise forms.ValidationError('Upload a JPG, PNG, or WebP image.')
        return upload


class AssetVerificationForm(forms.Form):
    decision = forms.ChoiceField(choices=[('LINK', 'Link to Existing Asset'), ('REGISTER', 'Register as New Asset'), ('LOCATION', 'Classify as Location-Based Concern')], widget=forms.RadioSelect)
    existing_asset = forms.ModelChoiceField(queryset=Asset.objects.all(), required=False)

    def clean(self):
        data = super().clean()
        if data.get('decision') == 'LINK' and not data.get('existing_asset'):
            self.add_error('existing_asset', 'Select the existing asset to link.')
        return data


class TicketMessageForm(forms.ModelForm):
    class Meta:
        model = TicketMessage
        fields = ('text', 'attachment')
        widgets = {'text': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Write a message to ticket participants…'})}

    def clean_attachment(self):
        upload = self.cleaned_data.get('attachment')
        if upload:
            if upload.size > 10 * 1024 * 1024:
                raise forms.ValidationError('Attachment must not exceed 10 MB.')
            allowed = {'image/jpeg', 'image/png', 'image/webp', 'application/pdf'}
            if getattr(upload, 'content_type', '') not in allowed:
                raise forms.ValidationError('Only JPG, PNG, WebP, and PDF attachments are allowed.')
        return upload

    def clean(self):
        data = super().clean()
        if not data.get('text') and not data.get('attachment'):
            raise forms.ValidationError('Enter a message or attach a file.')
        return data
