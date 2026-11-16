from django.test import TestCase

from apps.accounts.models import Department, Office

from .admin import CSVImportError, import_assets
from .models import Asset, AssetCategory


class AssetCSVImportTests(TestCase):
    def valid_row(self, **overrides):
        row = {
            'code': 'IT-PC-001',
            'name': 'Registrar Desktop Computer',
            'category': 'Computer and Laptop',
            'category_route_type': 'IT',
            'department': 'Administration',
            'responsible_office': 'MIS Office',
            'responsible_office_department': 'Management Information Systems',
            'office_type': 'IT',
            'building': 'Main Building',
            'floor': 'Ground Floor',
            'room': 'Registrar Office',
            'condition': 'Good',
            'status': 'Active',
            'criticality': 'Medium',
        }
        row.update(overrides)
        return row

    def test_import_creates_asset_and_missing_relations(self):
        result = import_assets([self.valid_row()])

        asset = Asset.objects.get(code='IT-PC-001')
        self.assertEqual(asset.category.route_type, 'IT')
        self.assertEqual(asset.department.name, 'Administration')
        self.assertEqual(asset.responsible_office.department.name, 'Management Information Systems')
        self.assertEqual(asset.responsible_office.office_type, 'IT')
        self.assertTrue(asset.qr_token)
        self.assertEqual(result['created'], 1)
        self.assertEqual(result['categories'], 1)
        self.assertEqual(result['departments'], 2)
        self.assertEqual(result['offices'], 1)

    def test_import_updates_by_code_without_replacing_qr(self):
        import_assets([self.valid_row()])
        original_token = Asset.objects.get(code='IT-PC-001').qr_token

        result = import_assets([self.valid_row(name='Updated Computer', condition='Fair')])

        asset = Asset.objects.get(code='IT-PC-001')
        self.assertEqual(asset.name, 'Updated Computer')
        self.assertEqual(asset.condition, 'Fair')
        self.assertEqual(asset.qr_token, original_token)
        self.assertEqual(result['updated'], 1)

    def test_asset_department_can_differ_from_existing_office_department(self):
        mis_department = Department.objects.create(name='Management Information Systems')
        Office.objects.create(name='MIS Office', department=mis_department, office_type='IT')

        import_assets([self.valid_row()])

        asset = Asset.objects.get(code='IT-PC-001')
        self.assertEqual(asset.department.name, 'Administration')
        self.assertEqual(asset.responsible_office.department.name, 'Management Information Systems')

    def test_invalid_row_rolls_back_complete_import(self):
        rows = [
            self.valid_row(),
            self.valid_row(code='FAC-AC-001', category_route_type='INVALID'),
        ]

        with self.assertRaises(CSVImportError):
            import_assets(rows)

        self.assertFalse(Asset.objects.exists())
        self.assertFalse(AssetCategory.objects.exists())
        self.assertFalse(Department.objects.exists())
        self.assertFalse(Office.objects.exists())
