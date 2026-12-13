<p align="center">
  <img src="myapp/static/myapp/yourworkshop-brand.jpg" alt="YourWorkshop — Explore. Enroll. Excel." width="440">
</p>

# YourWorkshop

Workshop Registration & Management Portal

YourWorkshop is a Django web application where visitors browse workshops, register without an account and track their application status. Staff manage workshops, schedules and registrations through a permission-aware administration interface. The portal combines a pinboard-inspired design with native Django security and configurable operating modes.

## Features

| Public portal | Staff administration |
| --- | --- |
| Workshop Pulse, title/code search, availability filters and three workshops per page | Operations Desk, workshop management, search and filters |
| Workshop details, preselected application form and input validation | Open or close registration, reschedule selected workshops |
| Unique `REG-XXXXXXXX` reference, printable Registration Passport and Application Journey | Review registrations and change statuses individually or in bulk |
| Schedule Awareness and branded error pages | Native Users, Groups and Permissions; related registrations and protected workshop associations |

## Technology stack

Python 3.12 · Django 5.2 LTS · SQLite · Django Templates and Forms · HTML/CSS · JavaScript · python-dotenv

## Installation and setup

Requires Python 3.1o or laterwithin the Django 5.2 supported range. Python 3.12 is recommended. Download or clone the repository, then open a terminal in the directory containing `manage.py`.

**1. Create a virtual environment.**

```text
python -m venv .venv
```

Activate it using the appropriate command:

| Environment | Command |
| --- | --- |
| Windows PowerShell | `.\.venv\Scripts\Activate.ps1` |
| Windows Command Prompt | `.venv\Scripts\activate.bat` |
| Linux/macOS | `source .venv/bin/activate` |

On Linux/macOS, use `python3` to create the environment if `python` is unavailable.

**2. Install dependencies and initialize the project (first run only).**

```text
python -m pip install -r requirements.txt
python setup_env.py
python manage.py migrate
python manage.py loaddata demo
python manage.py createsuperuser
```

`setup_env.py` creates a private `.env` with a random secret and defaults to assessment mode. It preserves existing configuration. Choose your own admin username and password; password entry is hidden.

The included fixture (`myapp/fixtures/demo.json`) provides seven workshops (four Python titles and one closed workshop) and three fictional registrations. Load it only into a fresh database. The sample references are `REG-A7C9D2F1` (Pending), `REG-B8D0E3A2` (Confirmed) and `REG-C9E1F4B3` (Cancelled).

## Run the application

```text
python manage.py runserver
```

- [Public portal](http://127.0.0.1:8000/)
- [Staff administration](http://127.0.0.1:8000/admin/)

Stop with `Ctrl+C`. On subsequent runs, activate the existing virtual environment and start the server; do not reload the fixture or recreate users unnecessarily.

### Operating modes

| `DJANGO_MODE` | Purpose | DEBUG | Transport |
| --- | --- | --- | --- |
| `assessment` (default) | Local assessment with branded errors | False | Loopback HTTP |
| `development` | Local coding and diagnostics | True | Local HTTP |
| `production` | Future HTTPS deployment | False | HTTPS |

To switch modes, stop the server, edit `DJANGO_MODE` in `.env` and restart. Environment variables override `.env`. Assessment mode serves local static assets with `DEBUG=False`. Do not expose the local modes publicly.

Production requires explicit hosts, HTTPS and an appropriate application server; `runserver` is disabled in that mode. Production also requires an email match for registration-status lookup and session-bound confirmation access. Local assessment retains the specified ID-only lookup. CSRF protection and permission checks remain enabled. Email matching is not identity verification.

See `.env.example` and the [Django deployment checklist](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/) for configuration guidance. Actual deployment, rate limiting, backups, monitoring and database concurrency review are outside the scope of this local submission.

For a configuration-only deployment check in PowerShell, stop the server and run:

```powershell
$env:DJANGO_MODE = "production"
python manage.py check --deploy
Remove-Item Env:DJANGO_MODE -ErrorAction SilentlyContinue
```

With the fresh local configuration, deployment checks may report W004/W008/W012/W016 in assessment mode and W018 additionally in development. The production defaults may report W005/W021 because HSTS subdomain and preload options are deliberate opt-ins. Warnings are not silenced. Enable those options only when domain-wide HTTPS and preload requirements are satisfied. A deployment check is not proof of production readiness.

## Application routes

| Method | Route | Purpose |
| --- | --- | --- |
| GET, HEAD | `/` | Catalogue and navigation |
| GET, HEAD | `/?q=python&page=2` | Example search with pagination |
| GET, HEAD | `/workshops/<int:pk>/` | Workshop details |
| GET | `/register/` | Registration form |
| GET | `/register/?workshop=3` | Preselected registration form |
| POST | `/register/` | Validate and save a registration |
| GET, HEAD | `/register/success/<str:registration_id>/` | Registration confirmation |
| GET | `/registration-status/` | Status lookup form |
| POST | `/registration-status/` | Retrieve current status |
| GET | `/admin/` | Admin entry point |

Public routes use the `myapp` namespace. Admin includes native authentication and model-management routes.

## Automated testing

Run from the directory containing `manage.py` with the environment activated and assessment mode selected:

```text
python manage.py check
python manage.py test
python manage.py makemigrations --check --dry-run
```

The suite contains 43 tests. Expected successful results: no ordinary system-check issues, `Ran 43 tests` followed by `OK`, and no pending model changes. Tests use a temporary database; intentional error and security tests may log warnings.

## Troubleshooting

| Issue | Action |
| --- | --- |
| Missing dependencies or database tables | Activate the environment, install requirements or run migrations as needed. |
| Missing secret | Run `python setup_env.py`. |
| PowerShell activation blocked | Use Command Prompt or `.venv\Scripts\python.exe` directly. |
| Forgotten admin password | Run `python manage.py changepassword YOUR_USERNAME`. |
| Staff login rejected | Check Active, Staff status and usable password; assign appropriate permissions. |
| 400 / 404 / 405 | Invalid request, missing page or unsupported method; use normal links and forms. |
| 403 | Check permissions; for CSRF rejection, open a fresh form, use the same hostname and allow cookies. |
| 500 | Inspect server logs when developing. |

Never disable CSRF protection to resolve a form error. Keep `.env`, local databases, credentials and virtual environments out of Git. Use fictional demonstration records.

## Screenshots

### Core workflow

| Screenshot | Evidence |
| --- | --- |
| [Workshop catalogue](screenshots/01-catalogue.png) | Three workshops per page, Workshop Pulse and pagination. |
| [Workshop search](screenshots/02-search-results.png) | Python search with matching workshops and pagination. |
| [Workshop details](screenshots/03-workshop-details.png) | Open workshop information and application link. |
| [Registration form](screenshots/04-registration-form.png) | Preselected workshop and fictional applicant details. |
| [Registration confirmation](screenshots/05-registration-confirmation.png) | Generated registration ID and printable Registration Passport. |
| [Registration status](screenshots/06-registration-status.png) | Current status and Application Journey for a fictional registration. |
| [Admin panel](screenshots/07-admin.png) | Staff Operations Desk or Registrations list. |

### Additional functionality and quality checks

| Screenshot | Evidence |
| --- | --- |
| [Closed workshop](screenshots/08-closed-workshop.png) | Registration is unavailable for a closed workshop. |
| [Schedule Awareness](screenshots/09-rescheduled-workshop.png) | Previous and revised workshop dates. |
| [Branded 404](screenshots/10-branded-404.png) | Friendly page-not-found response in assessment mode. |
| [Permission-aware administration](screenshots/11-permission-aware-admin.png) | Restricted staff interface with workshop-view permission. |
| [Form validation](screenshots/12-validation.png) | Invalid email or phone input with retained form values. |
| [No search results](screenshots/13-no-search-results.png) | Clear empty state for a query with no matches. |
| [Automated test results](screenshots/14-test-results.png) | Actual test command, 43 tests and OK if all pass. |
