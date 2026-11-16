import csv
import io
from datetime import datetime

from django import forms
from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.urls import path, reverse

from apps.accounts.models import Department, Office

from .models import Asset, AssetCategory


CSV_COLUMNS = (
    'code', 'name', 'category', 'category_route_type', 'category_description',
    'description', 'department', 'responsible_office', 'responsible_office_department',
    'office_type',
    'building', 'floor', 'room', 'brand', 'model', 'serial_number',
    'acquisition_date', 'installation_date', 'expected_service_life_years',
    'warranty_expiration', 'condition', 'status', 'criticality',
)
REQUIRED_COLUMNS = {'code', 'name', 'category', 'category_route_type'}


class AssetCSVUploadForm(forms.Form):
    csv_file = forms.FileField(
        label='Asset CSV file',
        help_text='Upload a UTF-8 CSV file no larger than 5 MB.',
        widget=forms.ClearableFileInput(attrs={'accept': '.csv,text/csv'}),
    )

    def clean_csv_file(self):
        upload = self.cleaned_data['csv_file']
        if upload.size > 5 * 1024 * 1024:
            raise forms.ValidationError('The CSV file must not exceed 5 MB.')
        if not upload.name.lower().endswith('.csv'):
            raise forms.ValidationError('Upload a file with the .csv extension.')
        return upload


class CSVImportError(Exception):
    def __init__(self, errors):
        self.errors = errors


def _choice(value, choices, label, default=None):
    value = (value or '').strip()
    if not value and default is not None:
        return default
    lookup = {str(item).casefold(): item for item, _ in choices}
    try:
        return lookup[value.casefold()]
    except KeyError as exc:
        allowed = ', '.join(str(item) for item, _ in choices)
        raise ValueError(f'{label} must be one of: {allowed}.') from exc


def _date(value, label):
    value = (value or '').strip()
    if not value:
        return None
    try:
        return datetime.strptime(value, '%Y-%m-%d').date()
    except ValueError as exc:
        raise ValueError(f'{label} must use YYYY-MM-DD format.') from exc


def _positive_integer(value, label):
    value = (value or '').strip()
    if not value:
        return None
    try:
        number = int(value)
    except ValueError as exc:
        raise ValueError(f'{label} must be a whole number.') from exc
    if number <= 0:
        raise ValueError(f'{label} must be greater than zero.')
    return number


def _validation_messages(error):
    if hasattr(error, 'message_dict'):
        return '; '.join(
            f'{field}: {", ".join(messages_)}'
            for field, messages_ in error.message_dict.items()
        )
    return '; '.join(error.messages)


def import_assets(rows):
    """Create or update assets by code; one invalid row rolls back the file."""
    counts = {'created': 0, 'updated': 0, 'categories': 0, 'departments': 0, 'offices': 0}
    errors = []
    seen_codes = set()
    seen_serials = set()

    with transaction.atomic():
        for line_number, raw_row in enumerate(rows, start=2):
            row = {
                str(key).strip(): (value or '').strip()
                for key, value in raw_row.items() if key is not None
            }
            try:
                missing_values = [column for column in REQUIRED_COLUMNS if not row.get(column)]
                if missing_values:
                    raise ValueError(f'Missing required value(s): {", ".join(sorted(missing_values))}.')

                code_key = row['code'].casefold()
                if code_key in seen_codes:
                    raise ValueError(f'Duplicate asset code in this file: {row["code"]}.')
                seen_codes.add(code_key)

                serial_number = row.get('serial_number') or None
                if serial_number:
                    serial_key = serial_number.casefold()
                    if serial_key in seen_serials:
                        raise ValueError(f'Duplicate serial number in this file: {serial_number}.')
                    seen_serials.add(serial_key)

                route_type = _choice(
                    row['category_route_type'],
                    AssetCategory._meta.get_field('route_type').choices,
                    'category_route_type',
                )
                category, was_created = AssetCategory.objects.get_or_create(
                    name=row['category'],
                    defaults={
                        'route_type': route_type,
                        'description': row.get('category_description', ''),
                    },
                )
                if not was_created and category.route_type != route_type:
                    raise ValueError(
                        f'Category "{category.name}" already uses route {category.route_type}; '
                        f'the CSV specifies {route_type}.'
                    )
                if was_created:
                    counts['categories'] += 1
                elif row.get('category_description') and not category.description:
                    category.description = row['category_description']
                    category.save(update_fields=['description'])

                department = None
                if row.get('department'):
                    department, was_created = Department.objects.get_or_create(name=row['department'])
                    if was_created:
                        counts['departments'] += 1

                responsible_office = None
                if row.get('responsible_office'):
                    office_type = _choice(
                        row.get('office_type'), Office._meta.get_field('office_type').choices,
                        'office_type', default=route_type,
                    )
                    responsible_office = Office.objects.filter(name=row['responsible_office']).first()
                    office_department_name = row.get('responsible_office_department')
                    if responsible_office:
                        was_created = False
                        if office_department_name and responsible_office.department.name != office_department_name:
                            raise ValueError(
                                f'Office "{responsible_office.name}" already belongs to '
                                f'"{responsible_office.department}", not "{office_department_name}".'
                            )
                    else:
                        office_department_name = office_department_name or row.get('department')
                        if not office_department_name:
                            raise ValueError(
                                'responsible_office_department is required when creating a new office.'
                            )
                        office_department, department_created = Department.objects.get_or_create(
                            name=office_department_name
                        )
                        if department_created:
                            counts['departments'] += 1
                        responsible_office = Office.objects.create(
                            name=row['responsible_office'],
                            department=office_department,
                            office_type=office_type,
                        )
                        was_created = True
                    if not was_created and responsible_office.office_type != office_type:
                        raise ValueError(
                            f'Office "{responsible_office.name}" already uses type '
                            f'{responsible_office.office_type}, not {office_type}.'
                        )
                    if was_created:
                        counts['offices'] += 1

                asset = Asset.objects.filter(code=row['code']).first()
                is_new = asset is None
                if is_new:
                    asset = Asset(code=row['code'])
                asset.name = row['name']
                asset.category = category
                asset.description = row.get('description', '')
                asset.department = department
                asset.responsible_office = responsible_office
                for field in ('building', 'floor', 'room', 'brand', 'model'):
                    setattr(asset, field, row.get(field, ''))
                asset.serial_number = serial_number
                asset.acquisition_date = _date(row.get('acquisition_date'), 'acquisition_date')
                asset.installation_date = _date(row.get('installation_date'), 'installation_date')
                asset.expected_service_life_years = _positive_integer(
                    row.get('expected_service_life_years'), 'expected_service_life_years'
                )
                asset.warranty_expiration = _date(
                    row.get('warranty_expiration'), 'warranty_expiration'
                )
                asset.condition = _choice(
                    row.get('condition'), Asset.CONDITION_CHOICES, 'condition', default='Good'
                )
                asset.status = _choice(
                    row.get('status'), Asset.STATUS_CHOICES, 'status', default='Active'
                )
                asset.criticality = _choice(
                    row.get('criticality'), Asset.CRITICALITY_CHOICES,
                    'criticality', default='Medium',
                )
                asset.full_clean()
                asset.save()
                counts['created' if is_new else 'updated'] += 1
            except (ValueError, ValidationError) as exc:
                detail = _validation_messages(exc) if isinstance(exc, ValidationError) else str(exc)
                errors.append(f'Row {line_number}: {detail}')

        if errors:
            raise CSVImportError(errors)

    return counts


@admin.register(Asset)
class AssetAdmin(admin.ModelAdmin):
    list_display = ('code', 'name', 'category', 'condition', 'status', 'responsible_office')
    list_filter = ('category', 'condition', 'status', 'criticality')
    search_fields = ('code', 'name', 'serial_number')
    readonly_fields = ('qr_token',)
    change_list_template = 'admin/assets/asset/change_list.html'

    def get_urls(self):
        custom_urls = [
            path(
                'import-csv/', self.admin_site.admin_view(self.import_csv_view),
                name='assets_asset_import_csv',
            ),
            path(
                'csv-template/', self.admin_site.admin_view(self.csv_template_view),
                name='assets_asset_csv_template',
            ),
        ]
        return custom_urls + super().get_urls()

    def changelist_view(self, request, extra_context=None):
        extra_context = extra_context or {}
        extra_context['csv_import_url'] = reverse('admin:assets_asset_import_csv')
        return super().changelist_view(request, extra_context=extra_context)

    def import_csv_view(self, request):
        if not (self.has_add_permission(request) and self.has_change_permission(request)):
            raise PermissionDenied

        form = AssetCSVUploadForm(request.POST or None, request.FILES or None)
        import_errors = []
        if request.method == 'POST' and form.is_valid():
            try:
                content = form.cleaned_data['csv_file'].read().decode('utf-8-sig')
            except UnicodeDecodeError:
                form.add_error('csv_file', 'The file must be saved using UTF-8 encoding.')
            else:
                reader = csv.DictReader(io.StringIO(content))
                headers = {header.strip() for header in (reader.fieldnames or []) if header}
                missing_headers = REQUIRED_COLUMNS - headers
                if missing_headers:
                    form.add_error(
                        'csv_file',
                        f'Missing required column(s): {", ".join(sorted(missing_headers))}.',
                    )
                else:
                    rows = list(reader)
                    if not rows:
                        form.add_error('csv_file', 'The CSV contains headers but no asset rows.')
                    else:
                        try:
                            result = import_assets(rows)
                        except CSVImportError as exc:
                            import_errors = exc.errors
                        else:
                            messages.success(
                                request,
                                f'CSV import complete: {result["created"]} asset(s) created, '
                                f'{result["updated"]} updated, {result["categories"]} categories, '
                                f'{result["departments"]} departments, and '
                                f'{result["offices"]} offices created.',
                            )
                            return redirect('admin:assets_asset_changelist')

        context = {
            **self.admin_site.each_context(request),
            'title': 'Import assets from CSV',
            'opts': self.model._meta,
            'form': form,
            'import_errors': import_errors,
            'all_columns': CSV_COLUMNS,
            'template_url': reverse('admin:assets_asset_csv_template'),
            'changelist_url': reverse('admin:assets_asset_changelist'),
        }
        return render(request, 'admin/assets/asset/import_csv.html', context)

    def csv_template_view(self, request):
        response = HttpResponse(content_type='text/csv; charset=utf-8')
        response['Content-Disposition'] = 'attachment; filename="asset-import-template.csv"'
        response.write('\ufeff')
        writer = csv.writer(response)
        writer.writerow(CSV_COLUMNS)
        writer.writerow([
            'FAC-AC-001', 'Room 201 Air Conditioner', 'Air-Conditioning and Ventilation',
            'FACILITY', 'Cooling and ventilation equipment', '', 'Academic Affairs',
            'Maintenance Office', 'General Services and Maintenance', 'FACILITY',
            'Main Building', 'Second Floor', 'Room 201',
            '', '', '', '', '', '10', '', 'Good', 'Active', 'High',
        ])
        writer.writerow([
            'IT-PC-001', 'Registrar Desktop Computer', 'Computer and Laptop', 'IT',
            'Desktop and laptop computers', '', 'Administration', 'MIS Office',
            'Management Information Systems', 'IT',
            'Main Building', 'Ground Floor', 'Registrar Office', '', '', '', '', '', '5', '',
            'Good', 'Active', 'Medium',
        ])
        return response


@admin.register(AssetCategory)
class AssetCategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'route_type')
    list_filter = ('route_type',)
    search_fields = ('name', 'description')
