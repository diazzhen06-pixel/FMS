# Asset CSV Import

Administrators with asset add/change permission can open **Administration >
Assets > Import CSV**. Every row is validated before changes are committed. If
one row is invalid, the complete import is rolled back.

## Required columns

- `code`: unique institutional asset code
- `name`: asset name
- `category`: category name; created when it does not exist
- `category_route_type`: `FACILITY` or `IT`

## Optional columns

- `category_description`, `description`
- `department`
- `responsible_office`
- `responsible_office_department`: the department containing the responsible
  office; required only when the importer must create that office
- `office_type`: `FACILITY`, `IT`, or `OTHER`; defaults to the category route
- `building`, `floor`, `room`
- `brand`, `model`, `serial_number`
- `acquisition_date`, `installation_date`, `warranty_expiration` (`YYYY-MM-DD`)
- `expected_service_life_years` (positive whole number)
- `condition`: `Good`, `Fair`, `Poor`, or `Critical`; defaults to `Good`
- `status`: `Active`, `Under Maintenance`, or `Retired`; defaults to `Active`
- `criticality`: `Low`, `Medium`, `High`, or `Critical`; defaults to `Medium`

Existing assets are matched by `code` and updated. Empty optional values are
saved as blank/null values. QR tokens and photos are not changed by CSV imports.
The downloadable template contains the correct headers and two example rows.

`department` means the department that owns or uses the asset. It does not have
to match `responsible_office_department`. For example, an air conditioner may be
used by Academic Affairs while Maintenance Office belongs to General Services
and Maintenance.
