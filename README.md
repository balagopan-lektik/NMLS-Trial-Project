# Authentication app setup

## Requirements

- Node.js 20.6 or newer
- PostgreSQL with a database account that can create tables

Install the project dependencies:

```powershell
npm install
```

## Create the database

In pgAdmin, create an application database and a separate test database. For example:

- `lektik_auth`
- `lektik_auth_test`

For a new database, open its Query Tool and run the contents of `queries.sql` to create the `users` table. For an existing `users` table, inspect and back up its data, then apply the one-time migration in `migrations/001_enforce_user_roles.sql`. It requires usernames and password hashes to be present, usernames to be unique, and existing non-null roles to use a recognized value. The PostgreSQL account used by the app must own the database or have permission to create tables; the session store creates its `user_sessions` table automatically.

If an existing role constraint uses title-case values (for example `General`), apply `migrations/002_normalize_user_roles.sql` after confirming existing role values are only case variants of the four supported roles.

If `users` already exists, do not run the `CREATE TABLE` statement again.

### NMLS company detail schema

After the base NMLS tables (`individuals`, `companies`, `employment_relationships`, `individual_licenses`, `individual_regulatory_actions`, `individual_names`) exist in your database, apply `migrations/004_company_nmls_details.sql` in pgAdmin's Query Tool (or with `psql`):

```powershell
psql $env:DATABASE_URL -f migrations/004_company_nmls_details.sql
```

This additive migration is idempotent and:

- Widens `companies.trade_name` to `TEXT` and adds extended company profile and branch-summary columns (without adding `companies.page_title` or modifying `individual_licenses`).
- Creates normalized lookup and company child tables: `regulators`, `resident_agents`, `company_names`, `company_licenses`, `company_license_trade_names`, `company_license_status_history`, and `company_regulatory_actions`.

## Entity browsing and role-based visibility

After signing in, users see the NMLS entity lists allowed by their current database role. Individual rows show the person's name and NMLS ID; company rows show the legal name and NMLS ID. Lists include all matching records and are not paginated or searchable.

| Role | Entity lists | Details |
| --- | --- | --- |
| `admin` | Individuals and companies | All stored entity fields and related records |
| `general` | Individuals and companies | Basic individual and company fields |
| `individual` | All individuals | Basic individual fields |
| `company` | All companies | Basic company fields |

Individual and company roles are category-wide: accounts are not linked to a particular NMLS entity. Basic individual details include NMLS ID, phone, fax, other names, prior other names, prior legal names, and regulatory actions. Basic company details include NMLS ID, street address, mailing address, phone, toll-free number, fax, website, and email. Public registration assigns the `general` role, which can browse both entity lists and those basic details.

### Entity profiles

Individual and company profiles use a centered layout. Basic information is grouped into compact rows for identity, contact, names, and company details; available regulatory-action status links to the action records. Missing fields are omitted. Admins can expand an individual's employment history. Profiles show up to five prioritized license records initially; when more are available, admins can expand the list to view all of them. These disclosures do not change role permissions.

Admins can also expand a company branch summary to see stored active and inactive branch counts and open the stored branches link on NMLS Consumer Access. The database does not contain individual branch-location records, so the profile does not display a location list. Non-admin roles continue to see only the basic details listed above and do not see admin-only profile sections.

## Configure environment variables

On first setup, copy `.env.example` to `.env` for the application and `.env.test` for tests. In PowerShell:

```powershell
Copy-Item .env.example .env
Copy-Item .env.example .env.test
```

Do not run the `.env.test` copy command again if that file already contains local credentials.

Set `DATABASE_URL` to the appropriate database connection string. For example:

```text
postgresql://postgres:<password>@localhost:5432/lektik_auth
```

Use the test database in `.env.test`. URL-encode special characters in the database password.

Generate a session secret locally:

```powershell
node -e "console.log(require('node:crypto').randomBytes(32).toString('hex'))"
```

Put the generated value in `SESSION_SECRET` in each environment file. Do not commit `.env` or `.env.test`; both are ignored by Git.

## Run and test

Start the app using `.env`:

```powershell
npm start
```

Run the HTTP session-persistence test against the database configured in `.env.test`:

```powershell
npm test
```

The test sends two HTTP requests with the same session cookie and checks that session data was persisted in PostgreSQL.

## Seed the initial administrator

Create a local `.env.admin` file (it is ignored by Git) containing `ADMIN_USERNAME` and a strong `ADMIN_PASSWORD`. Do not put the password in SQL, source files, or a command-line argument. Then run:

```powershell
node --env-file=.env --env-file=.env.admin scripts/seed-admin.js
```

The script hashes the password with bcrypt and inserts an `admin` account. It does not update an existing account; choose a new username if the seed reports a duplicate.

## Change an account role

Role changes are operator-managed in PostgreSQL. After verifying the target account, use pgAdmin or another trusted database client to run an update such as:

```sql
UPDATE users SET role = 'company' WHERE username_ = 'target-username';
```

Only `admin`, `general`, `individual`, and `company` are accepted by the database constraint.
