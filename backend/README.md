# Django Ninja backend

The backend uses Django and Django Ninja. The React/Vite frontend remains a separate service, and the NMLS scraper remains an independent utility.

## Requirements

- Python 3.10 or newer
- PostgreSQL with the existing NMLS entity tables
- Node.js 20.19 or newer (or 22.12 or newer) for the frontend

## Configure and run

From the repository root, copy `.env.example` to `.env`. Set a unique `DJANGO_SECRET_KEY`, the PostgreSQL `DATABASE_URL`, and exact comma-separated `FRONTEND_ORIGINS`. URL-encode special characters in PostgreSQL credentials.

Create a Python environment and install backend dependencies:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
```

Apply Django-owned migrations and start the API:

```powershell
.\.venv\Scripts\python.exe backend\django_service\manage.py migrate
.\.venv\Scripts\python.exe backend\django_service\manage.py runserver localhost:8000
```

The API health check is available at `http://localhost:8000/health`, and the Django Ninja OpenAPI schema is served at `http://localhost:8000/api/schema`. Django migrations create Django account and authentication tables; they do not create or alter the existing NMLS tables.

Ensure `migrations/003_nmls_scraping_schema.sql`, `migrations/004_company_nmls_details.sql`, and `migrations/005_expand_nmls_schema.sql` have been applied to the PostgreSQL database configured by `DATABASE_URL` (in that order). These SQL scripts are separate from `manage.py migrate` and must be applied directly to PostgreSQL (for example via `psql` or pgAdmin); the `004` script can be rerun, adds missing company-detail columns, and removes obsolete page-title columns and their stored values, and the `005` script can be rerun to widen NMLS `VARCHAR(N)` columns to `TEXT`, ensure `individual_licenses.regulator_name` is nullable, add supplemental individual license columns, and create `individual_license_status_history` and `individual_office_locations`.

Start the frontend in a second PowerShell window:

```powershell
Set-Location frontend
npm install
npm run dev -- --host localhost --port 5173
```

The local frontend origin is `http://localhost:5173`, and the frontend API default is `http://localhost:8000`. Configure that exact frontend origin in `FRONTEND_ORIGINS`; credentialed CORS must not use a wildcard. If the API uses a different origin, set `VITE_API_BASE_URL` in `frontend/.env.local` and add the exact Vite origin to `FRONTEND_ORIGINS`.

## Authentication and initial administrator

The authentication API is available at `/api/auth/register`, `/api/auth/login`, `/api/auth/me`, `/api/auth/refresh`, and `/api/auth/logout`. The browser uses credentialed requests. Obtain CSRF proof from `/api/auth/csrf` before state-changing requests, and send it in `X-CSRF-Token` with the configured frontend `Origin`. Registration creates a `general` account regardless of any role value in the request. Login sets access and refresh JWTs as HttpOnly cookies; token values are not returned in JSON or made available to frontend JavaScript. The frontend refreshes cookies after a protected request returns 401, then retries that request once. Refresh rotates the refresh token, and logout revokes it and clears both cookies.

For local HTTP development, set `DJANGO_DEBUG=true` and `JWT_COOKIE_SECURE=false`. Production must use HTTPS, `DJANGO_DEBUG=false`, secure cookies, and exact deployed frontend origins. Do not mix `localhost` and `127.0.0.1` between the frontend and API; they are distinct origins.

Create the initial administrator after applying migrations. Supply credentials through the process environment; do not put real credentials in source control or command history:

```powershell
$env:ADMIN_USERNAME = "admin"
$env:ADMIN_PASSWORD = "<strong unique password>"
.\.venv\Scripts\python.exe backend\django_service\manage.py bootstrap_admin
```

The command fails if either value is missing or the username already exists. The password is stored using Django's password hasher. Provision subsequent administrators through Django's trusted administrative tooling, not public registration.

## Browser smoke check

Start Django on `localhost:8000` and Vite on `localhost:5173` with `FRONTEND_ORIGINS=http://localhost:5173`. In the browser, register a new account, sign in, and open the directory. Confirm the login response sets HttpOnly access/refresh cookies, `/api/auth/me` succeeds, and the directory/profile requests include credentials. Browser developer tools should show successful CORS preflights for `X-CSRF-Token`; JavaScript must not read the auth cookies. Check logout clears both auth cookies.

## Cutover and rollback

Plan cutover against a staging copy first. Django uses a new account store: existing FastAPI account records, password hashes, and sessions are not migrated, so users must register again. Django migrations own only Django account/auth/token tables; they do not update or remove NMLS data or the legacy authentication tables.

Before a production cutover, confirm `DATABASE_URL` points to the intended database and take a full PostgreSQL backup:

```powershell
$backupPath = Join-Path $PWD "lektik-pre-django.dump"
pg_dump --format=custom --file="$backupPath" --dbname="$env:DATABASE_URL"
pg_restore --list "$backupPath"
```

Keep the backup outside the application database and verify that the archive can be listed before proceeding. Apply only the Django migrations and bootstrap the replacement administrator:

```powershell
.\.venv\Scripts\python.exe backend\django_service\manage.py migrate
$env:ADMIN_USERNAME = "admin"
$env:ADMIN_PASSWORD = "<strong unique password>"
.\.venv\Scripts\python.exe backend\django_service\manage.py bootstrap_admin
```

Before switching traffic, verify `/health`, `/api/schema`, cookie/CSRF behavior, registration, login, `/api/auth/me`, role-filtered directory/profile requests, refresh, and logout on staging with the existing NMLS schema. Then switch traffic to Django and communicate that every user must register again; only the trusted bootstrap path creates the initial administrator.

If cutover validation fails, route traffic back to the prior backend. Do not reverse Django migrations, restore over the live database, or drop any tables as part of rollback. Django-created accounts are not synchronized to the former account store, and existing credentials/sessions remain available only in the legacy store. Restore the full backup only if database recovery is required, and restore to a separately verified target.

Retain the legacy `users`, `user_sessions`, and `fastapi_sessions` tables throughout the agreed rollback window. After the window expires, verify a current full backup, confirm NMLS table counts/data are unchanged, and obtain operator approval before a separately planned cleanup of legacy auth data. No Django migration or cutover command drops those tables.

## Tests

Use a dedicated, disposable PostgreSQL test database. Set `DATABASE_URL` in the test process to that database; Django's test runner creates a separate `test_` database for the run and removes it afterward.

```powershell
$env:DATABASE_URL = "postgresql://<user>:<password>@localhost:5432/lektik_auth_test"
.\.venv\Scripts\python.exe backend\django_service\manage.py test accounts api
```

Do not point test runs at the application database. Tests that exercise NMLS queries require the dedicated test database to contain the existing NMLS schema.
