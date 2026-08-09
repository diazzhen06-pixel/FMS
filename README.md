# RMMC-MI Facility Maintenance System

This Django project contains a placeholder conversion of Stitch-generated screen designs into a working preview environment for the RMMC-MI Facility Maintenance System.

## Setup

1. Create and activate a Python virtual environment.
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Create the MariaDB/MySQL database:
   ```bash
   mysql -u root -p < database/bootstrap.sql
   ```
4. Copy `.env.example` to `.env` and update database settings. The default
   database name is `rmmc_facility_system`.
5. Run migrations (Django creates and updates all tables):
   ```bash
   python manage.py migrate
   ```
6. Start the development server:
   ```bash
   python manage.py runserver
   ```

Do not maintain a separate hand-written table schema. Changes to application
tables should be made in each app's `models.py`, followed by
`python manage.py makemigrations` and `python manage.py migrate`.

## Preview URLs

- /login/
- /requester/dashboard/
- /requester/qr-asset/
- /requester/report-issue/
- /requester/tickets/
- /requester/tickets/MT-2026-000001/
- /property/dashboard/
- /property/assets/
- /officer/dashboard/
- /officer/ticket-review/
- /technician/dashboard/
- /technician/work-order/WO-2026-000001/
- /dev/screens/
