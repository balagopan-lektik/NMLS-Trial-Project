# Lektik web application

The web application uses a React frontend built with Vite and a FastAPI backend. The standalone NMLS scraper remains a separate utility.

## Requirements

- Python 3.10 or newer
- Node.js 20.19 or newer (or 22.12 or newer)
- PostgreSQL with the existing Lektik user and NMLS data tables

## Database setup

The web application uses the existing PostgreSQL `users`, individual, company, and related-record tables. Preserve existing account and NMLS data when upgrading. Apply the existing schema migrations as needed for the database; the web cutover adds only the FastAPI session table:

```powershell
$env:DATABASE_URL = "postgresql://<user>:<password>@localhost:5432/lektik_auth"
psql $env:DATABASE_URL -f migrations/005_fastapi_sessions.sql
```

FastAPI stores its opaque sessions in `fastapi_sessions`. It does not migrate or remove the legacy `user_sessions` table.

## Configure and run locally

Copy `.env.example` to `.env` and set `DATABASE_URL` to the application database. The example includes the local Vite origin and development cookie setting. Special characters in PostgreSQL URL credentials must be URL-encoded.

Create a Python environment and install backend dependencies from the repository root:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
```

In one PowerShell window, start FastAPI on port `8000`:

```powershell
$env:PYTHONPATH = "backend"
.\.venv\Scripts\python.exe -m uvicorn lektik_api.main:app --app-dir backend --env-file .env --reload --port 8000
```

In a second window, install and start Vite on port `5173`:

```powershell
Set-Location frontend
npm install
npm run dev -- --host localhost --port 5173
```

The frontend defaults to `http://localhost:8000` for the API. Set `VITE_API_BASE_URL` in the frontend environment if the API uses a different origin. Configure `FRONTEND_ORIGINS` to the exact frontend origin; never use `*` with credentialed requests. Set `SESSION_COOKIE_SECURE=true` when serving over HTTPS; use `false` only for local HTTP development.

Check backend readiness at `http://localhost:8000/health`. The frontend and backend must both be running, and browser requests use the session cookie and CSRF token automatically.

## Tests

Use a dedicated PostgreSQL test database; do not point `TEST_DATABASE_URL` at the application database. In PowerShell, set its URL and run the backend integration tests:

```powershell
$env:TEST_DATABASE_URL = "postgresql://<user>:<password>@localhost:5432/lektik_auth_test"
$env:PYTHONPATH = "backend"
.\.venv\Scripts\python.exe -m pytest backend\tests -q
```

Run the frontend tests, linter, and production build from `frontend`:

```powershell
Set-Location frontend
npm test
npm run lint
npm run build
```

The backend tests require a test database containing the existing application tables. They apply `migrations/005_fastapi_sessions.sql` and create uniquely named records for their cases.

## Initial administrator

See [backend/README.md](./backend/README.md) for the trusted administrator seed procedure and backend-specific settings.

## Authentication and cutover

FastAPI uses its own PostgreSQL-backed session format and cookie. Existing Express sessions are not compatible; users must sign in once after switching to the new frontend and API. Public registration assigns the `general` role. Role changes remain operator-managed in PostgreSQL.

## Entity browsing and role-based visibility

After signing in, users see the NMLS entity lists allowed by their current database role. Individual rows show the person's name and NMLS ID; company rows show the legal name and NMLS ID. Lists include all matching records and are not paginated or searchable.

| Role | Entity lists | Details |
| --- | --- | --- |
| `admin` | Individuals and companies | All stored entity fields and related records, including names in Basic Information |
| `general` | Individuals and companies | Basic individual and company fields, including names in Basic Information |
| `individual` | All individuals | Basic individual fields, including the individual's name in Basic Information |
| `company` | All companies | Basic company fields, including the company's legal name in Basic Information |

Individual and company roles are category-wide: accounts are not linked to a particular NMLS entity. Basic individual details include the individual's name, NMLS ID, phone, fax, other names, prior other names, prior legal names, and regulatory actions. Basic company details include the company's legal name, NMLS ID, street address, mailing address, phone, toll-free number, fax, website, and email. Names are available to every role authorized to open the corresponding profile; other fields and related records remain restricted by role. Public registration assigns the `general` role, which can browse both entity lists and those basic details.

### Entity profiles

Individual and company profiles use a centered layout. Basic Information includes a labeled Name field (the composed individual name or company legal name) for every authorized viewer and is grouped into compact rows for identity, contact, names, and company details; available regulatory-action status links to the action records. Missing fields are omitted. Admins can expand an individual's employment history. Profiles show up to five prioritized license records initially; when more are available, admins can expand the list to view all of them. These disclosures do not change role permissions.

Admins can also expand a company branch summary to see stored active and inactive branch counts and open the stored branches link on NMLS Consumer Access. The database does not contain individual branch-location records, so the profile does not display a location list. Non-admin roles continue to see only the basic details listed above and do not see admin-only profile sections.
