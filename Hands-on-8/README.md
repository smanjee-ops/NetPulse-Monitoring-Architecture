# Hands-on 8: NetPulse Django Fundamentals and Admin

This independent Django implementation uses the NetPulse device-monitoring scenario, not the previous FastAPI/React application or its database. It provides Django Admin CRUD, an ORM-backed dashboard, and a server-rendered inventory. The Django project configures the whole site; the `devices` app owns the device model, Admin, views, templates, and management command.

## What Was Learned

- Define a model, make and apply migrations, and manage records through Django Admin.
- Use Django's model-template-view (MTV) flow and ORM queries to render database-backed pages.
- Filter inventory with GET parameters without changing stored devices.
- Seed a fresh database repeatably without overwriting existing learner records.
- Test models, Admin, views, filters, and management commands with an isolated test database.

## Setup and Run

Run all commands from this `Hands-on-8` directory. Python 3.12 and Django 5.2 were used for this walkthrough. This project uses its own `db.sqlite3` in this directory; never copy or point it at the earlier NetPulse database.

Linux/macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver 127.0.0.1:8085
```

Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver 127.0.0.1:8085
```

Create your own superuser interactively; never share or commit its password. Open http://127.0.0.1:8085/admin/ and sign in to add, change, search, filter, or delete devices using Django's built-in Admin. The dashboard's Add Device button opens the Admin creation page and requires an authorized login. If 8085 is occupied, choose a different free port.

The generated development settings use an ephemeral secret key when `DJANGO_SECRET_KEY` is not set. This avoids committing a secret but invalidates signed sessions after a server restart. Set `DJANGO_SECRET_KEY` to a private, persistent value in your environment to retain sessions; do not commit it. The configuration is for local development, not production.

## Important Files

| File | Responsibility |
| --- | --- |
| [manage.py](manage.py) | Django management command entry point |
| [netpulse_django/settings.py](netpulse_django/settings.py) | Project configuration and independent SQLite database |
| [netpulse_django/urls.py](netpulse_django/urls.py) | Admin and device URL routing |
| [devices/models.py](devices/models.py) | Device fields, choices, default status, and readable name |
| [devices/migrations/0001_initial.py](devices/migrations/0001_initial.py) | Initial device table migration |
| [devices/admin.py](devices/admin.py) | Device Admin columns, ordering, search, and filters |
| [devices/views.py](devices/views.py) | ORM totals and filtered inventory queries |
| [devices/templates/devices](devices/templates/devices) | Inherited templates and shared inventory table |
| [devices/static/devices/style.css](devices/static/devices/style.css) | Responsive dashboard styling |
| [devices/management/commands/seed_devices.py](devices/management/commands/seed_devices.py) | Repeatable seed management command |
| [devices/tests.py](devices/tests.py) | Isolated model, Admin, dashboard, filter, and seed tests |

## Model, Migrations, and Admin

`Device` has a unique `device_id`, `device_name`, Router/Switch/Server `device_type`, `ip_address`, Online/Offline `status` (default Online), `location`, and automatic `created_at`. Admin lists ID, name, type, IP, status, and location; searches ID/name/IP; filters type/status; and orders by ID.

```bash
python manage.py check
python manage.py makemigrations
python manage.py migrate
python manage.py makemigrations --check --dry-run
python manage.py showmigrations devices
python manage.py test devices
```

The verified migration output showed `[X] 0001_initial` and `No changes detected`. The initial model/Admin stage passed three tests.

## Dashboard and MTV

| Route | Result |
| --- | --- |
| `/` | Global device, online, offline, and distinct-location totals; first five devices by ID |
| `/devices/` | Full inventory with search, type/status filters, and clear action |
| `/admin/` | Built-in authenticated Admin, including device CRUD |

The browser requests a URL, Django routes it to a view, the view queries the model using the ORM and SQLite, and the template renders HTML back to the browser. Templates inherit from `base.html` and use blocks, loops, and conditionals. Search matches device ID, name, IP, or location; search and filters can be combined. Dashboard totals are global and reflect saved data, not filter selections. A fresh, unseeded database displays four zeros and an empty inventory.

## Seed and ORM

```bash
python manage.py seed_devices
python manage.py seed_devices
python manage.py shell
```

The command defines five routers, five switches, and five servers across Chennai, Bengaluru, Hyderabad, Coimbatore, and Mumbai. On a fresh database, it produces 15 devices, 11 Online, 4 Offline, and 5 locations. `get_or_create` uses the unique ID; existing records are left unchanged, so totals may differ when learner data already exists. The verified local output was:

```text
Created: 15; existing: 0; current total: 15
Created: 0; existing: 15; current total: 15
```

In the Django shell, try these ORM queries:

```python
from devices.models import Device
Device.objects.all()
Device.objects.count()                              # 15
Device.objects.filter(status='Offline').count()     # 4
Device.objects.filter(device_type='Router').count() # 5
Device.objects.filter(location='Chennai').count()   # 3
Device.objects.filter(device_name__icontains='router').count() # 5
```

The ORM translates `all()` to a SQL `SELECT`, `count()` to `COUNT`, and `filter()` to `WHERE` predicates; `icontains` is a case-insensitive substring match. Values shown are from the fresh demo database.

## Validation and Evidence

```bash
python manage.py check
python manage.py test
python manage.py seed_devices
```

The final check reported no issues and all 8 tests passed. Tests create and destroy a separate test database; they do not modify the local learner database. The live browser check showed `15 / 11 / 4 / 5`; searching Bengaluru with Router and Offline returned `RTR-002`, and Clear filters restored all 15 rows. The Admin search, filters, and Add Device form were verified in isolated authenticated tests, including a successful create. To capture Admin evidence in the browser, create your own superuser and sign in; no superuser was created automatically.

Evidence checklist:

- Dashboard totals and inventory: [dashboard screenshot](dashboard-output.png).
- Admin Devices list with Add and Change actions: capture after interactive superuser login.
- Search and combined status/type filter results: [filter screenshot](filter-output.png). Add Device redirects to Admin login when signed out.
- First and second seed outputs above and a passing `python manage.py test` terminal capture.

![NetPulse Django dashboard with 15 total devices, 11 online, 4 offline, and 5 locations](dashboard-output.png)