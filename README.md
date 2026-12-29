# Lektik web application

The web application uses a React frontend built with Vite and a Django Ninja backend. The standalone NMLS scraper remains a separate utility.

## Standalone scraper

Install the scraper dependencies and browser:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-scraper.txt
.\.venv\Scripts\python.exe -m patchright install chromium
.\.venv\Scripts\python.exe scraping.py
```

In `scraping.py`, set the `OCR_ENGINE` variable to `ddddocr` (the default) or
`easyocr` to select the recognizer. Only the selected model is initialized;
EasyOCR may download model weights on its first run. A failed recognition or a
visible challenge after submission stops processing that entity. A challenge
disappearing alone does not guarantee that the intended entity page loaded.
Set `ENTITY_TYPE` to `INDIVIDUAL` (the default) or `COMPANY` for the IDs in
`TARGET_IDS`.
When the CAPTCHA page displays its terms agreement checkbox, the scraper checks
it automatically before submission. Review and agree to the site's terms
before running the scraper.

For `INDIVIDUAL` pages, `parse_entity_html()` reads the loaded HTML directly
(including collapsed details without clicking dropdown triggers) and returns an
in-memory dictionary aligned with the Django/PostgreSQL NMLS models without
writing to any database. Top-level keys are `entity_type`, `nmls_id`,
`individual`, `names`, `federal_registrations`, `state_licenses`,
`employment_relationships`, `office_locations`, `regulatory_actions`, and
`warnings`.

For `COMPANY` pages, `parse_entity_html()` likewise returns an in-memory
dictionary aligned with the Django/PostgreSQL company models without writing to
any database. Top-level keys are `entity_type`, `nmls_id`, `company`, `names`,
`licenses`, `regulatory_actions`, and `warnings` (each license includes nested
`regulator`, `resident_agent`, `trade_names`, and `status_history`).

### Persisting scraped entities

`persist_entity.py` persists parsed `INDIVIDUAL` and `COMPANY` records directly
to PostgreSQL using `psycopg` v3 (no Django bootstrap and no schema changes).
`requirements-scraper.txt` includes `psycopg[binary]` and `python-dotenv` for
standalone scraper installs.

- Set `DATABASE_URL` in your environment or `.env` file before running
  `scraping.py`. URL-encode special characters in credentials; error messages
  redact `DATABASE_URL` and password values.
- Back up existing PostgreSQL data before running `scraping.py` against the live
  application database (for example, `pg_dump "$DATABASE_URL" > backup.dump`).
- Before writing, `persist_entity.py` checks `information_schema.columns` to
  confirm the tables and columns from `migrations/003_nmls_scraping_schema.sql`,
  `migrations/004_company_nmls_details.sql`, and
  `migrations/005_expand_nmls_schema.sql` exist and raises
  `SchemaCompatibilityError` if anything is missing. Apply `005` directly to
  PostgreSQL (for example via `psql` or pgAdmin) after `003` and `004`; Django
  `manage.py migrate` does not run it.
- Each entity commits or rolls back inside a single transaction. Upserts are
  non-destructive (`COALESCE` preserves existing non-null values when a later
  scrape omits them).
- Parser-only fields without matching schema columns (`display_name` and
  `has_regulatory_actions` on `individuals`) are ignored safely. Individual
  regulatory actions with missing or blank `action_source` are stored with
  `action_source = "None"`. Invalid/incomplete child rows and ambiguous
  individual child matches are skipped and reported in the save summary
  warnings instead of failing the entire entity.
- For `employment_relationships`, a minimal `companies` stub row is created
  (`ON CONFLICT (nmls_id) DO NOTHING`) only when both `company_nmls_id` and
  `company_legal_name` are present; existing company rows are never overwritten.
- Run `test_persist_entity.py` for unit tests, or set `TEST_DATABASE_URL` to a
  disposable PostgreSQL database containing migrations `003`, `004`, and `005`
  to enable the real `ON CONFLICT` integration tests. Never point
  `TEST_DATABASE_URL` at the live application database.

## Requirements

- Python 3.10 or newer
- Node.js 20.19 or newer (or 22.12 or newer)
- PostgreSQL with the existing NMLS entity tables

## Database and account behavior

Django migrations create the replacement account, authentication, and token tables. They do not create, alter, or migrate the existing NMLS tables. Existing accounts, password hashes, and legacy sessions are not carried forward; users must register again after cutover. Keep legacy authentication data available during the rollback window. See [backend/README.md](./backend/README.md) for account bootstrap and backend setup.

## Configure and run locally

Copy `.env.example` to `.env`, use a unique `DJANGO_SECRET_KEY`, and set `DATABASE_URL`. The example configures the local frontend origin and development cookie policy. URL-encode special characters in PostgreSQL credentials.

Install backend dependencies from the repository root:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
.\.venv\Scripts\python.exe backend\django_service\manage.py migrate
.\.venv\Scripts\python.exe backend\django_service\manage.py runserver localhost:8000
```

In a second PowerShell window, start the frontend:

```powershell
Set-Location frontend
npm install
npm run dev -- --host localhost --port 5173
```

The Vite origin is `http://localhost:5173`; the API default is `http://localhost:8000`. `FRONTEND_ORIGINS` must contain the exact Vite origin, with no wildcard. For a different API origin, set `VITE_API_BASE_URL` in `frontend/.env.local`. Keep the hostname consistent (`localhost` versus `127.0.0.1` changes the origin).

Local HTTP development uses `DJANGO_DEBUG=true` and `JWT_COOKIE_SECURE=false`. Production deployments require HTTPS, secure cookies, `DJANGO_DEBUG=false`, and exact deployed origins. Browser requests use HttpOnly access/refresh JWT cookies, credentialed fetches, and CSRF proof on state-changing requests; the frontend never reads or stores JWTs.

Check readiness at `http://localhost:8000/health`. The OpenAPI schema is at `http://localhost:8000/api/schema`. See [backend/README.md](./backend/README.md) for the administrator bootstrap, browser smoke check, and test-database guidance.

## Tests

Run Django tests with isolated SQLite settings for auth/API behavior:

```powershell
$env:DJANGO_SECRET_KEY = "local-test-key-with-at-least-32-characters"
$env:DATABASE_URL = "sqlite:///:memory:"
.\.venv\Scripts\python.exe backend\django_service\manage.py test accounts api
```

NMLS SQL integration tests require a dedicated disposable PostgreSQL test database containing the existing NMLS schema. Never run tests against the application database. Run frontend checks from `frontend`:

```powershell
Set-Location frontend
npm test
npm run lint
npm run build
```

## Authentication and cutover

Public registration assigns the `general` role. Bootstrap the initial Django administrator before directing traffic to Django. Existing accounts and FastAPI sessions are intentionally not migrated. The [backend cutover and rollback guide](./backend/README.md#cutover-and-rollback) covers backups, data safety, legacy auth-table retention, and cleanup timing.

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
