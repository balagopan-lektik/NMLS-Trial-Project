# Design

## Context

See `proposal.md` for motivation and scope. Both `INDIVIDUAL` and `COMPANY` parsing in `scraping.py` are complete and return model-aligned dictionaries without performing database I/O. The backend uses `managed = False` Django models (`backend/django_service/api/models.py`) backed by PostgreSQL tables defined in `migrations/003_nmls_scraping_schema.sql` and `migrations/004_company_nmls_details.sql`. `requirements-scraper.txt` is intentionally independent of Django, while `requirements.txt` already pins `psycopg==3.3.9` and `psycopg-binary==3.3.9`.

## Goals / Non-Goals

**Goals:**
- Keep browser scraping (`scraping.py`) and PostgreSQL persistence (`persist_entity.py`) cleanly decoupled.
- Reuse the exact existing schema with zero migrations and zero Django bootstrap.
- Guarantee idempotent, non-destructive, per-entity transactional persistence for both `INDIVIDUAL` and `COMPANY` records.
- Make every skipped, unsupported, invalid, or ambiguous record visible in the returned save summary.

**Non-Goals:**
- Modifying `migrations/`, Django models, backend APIs, or frontend code.
- Adding new tables or columns (e.g., for `office_locations` or `individuals.display_name`).
- Building an internal HTTP ingestion API (appropriate for a later multi-service deployment).
- Changing HTML parsing, entity selection, or CAPTCHA/terms behavior.

## Decisions

### Direct `psycopg` v3 in a standalone `persist_entity.py`
Use `psycopg` v3 with parameterized SQL and `DATABASE_URL` loaded from environment / `.env` via `python-dotenv`, adding `psycopg[binary]` and `python-dotenv` to `requirements-scraper.txt`.
- *Why*: Matches the already-separated scraper dependency file and `managed = False` Postgres schema, enables native `ON CONFLICT` upserts and explicit transaction control, and avoids fragile `django.setup()` coupling to backend settings.
- *Alternatives considered*:
  - Bootstrapping Django ORM from `scraping.py`: rejected due to tight coupling to `PYTHONPATH`, `DJANGO_SECRET_KEY`, and backend settings.
  - Internal Django ingestion API: deferred as unnecessary complexity for the current standalone workflow.

### Pre-flight schema compatibility check
Define a dictionary of required tables and columns matching `003` and `004`, and query `information_schema.columns` (for the active schema) once per connection before writes. Raise an explicit `SchemaCompatibilityError` listing missing tables/columns without executing DDL or logging credentials.
- *Alternative*: Letting SQL statements fail mid-entity — rejected because partial context and raw SQL errors are harder to diagnose.

### Constraint-aware upsert and deduplication strategy
`companies` and all its child tables in `004` have unique constraints or unique expression indexes, so use `INSERT ... ON CONFLICT ... DO UPDATE SET col = COALESCE(EXCLUDED.col, table.col)` (or `DO NOTHING` for pure join/tag rows like `company_names` and `company_license_trade_names`):
- `companies`: conflict on `(nmls_id)`
- `company_names`: conflict on `(company_id, name_type, name)`
- `regulators`: conflict on `(name)` (preserve existing non-null `home_url`, `complaint_url`)
- `resident_agents`: conflict on the coalesced 6-column unique index `(COALESCE(company_name,''), COALESCE(agent_name,''), COALESCE(title,''), COALESCE(address,''), COALESCE(phone,''), COALESCE(fax,''))` (fetch existing `id` when matched)
- `company_licenses`: conflict on `(nmls_license_record_id)`
- `company_license_trade_names`: conflict on `(company_license_id, trade_name)`
- `company_license_status_history`: conflict on `(company_license_id, start_date, authorized_to_conduct_business)`
- `company_regulatory_actions`: conflict on `(company_id, regulator_name, action_type, COALESCE(action_date, DATE '0001-01-01'), COALESCE(docket_number, ''))`

`individuals` has `UNIQUE(nmls_id)` (use `ON CONFLICT (nmls_id) DO UPDATE SET col = COALESCE(EXCLUDED.col, individuals.col)`), ignoring parser-only `display_name` and `has_regulatory_actions`. Its child tables in `003` lack unique constraints, so use conservative `SELECT` -> `INSERT` / non-destructive `UPDATE` inside the transaction:
- `individual_names`: match `(individual_id, name_type, name)` (skip if already present; insert if none)
- `individual_licenses`: require non-empty `regulator_name`. Match on `(individual_id, regulator_name, license_number)` when `license_number` is present, else `(individual_id, regulator_name, license_type, original_issue_date)` using `IS NOT DISTINCT FROM`. Zero matches -> insert; one match -> non-destructive update; >1 matches -> skip and warn (ambiguous).
- `individual_regulatory_actions`: require non-empty `action_source`. Match on `(individual_id, action_source, authority_type, action_type, issue_date, summary)` using `IS NOT DISTINCT FROM`. Zero -> insert; one -> non-destructive update (`source_url`); >1 -> skip and warn.
- `employment_relationships`: require both `company_nmls_id` and `company_legal_name`. Ensure company row exists with `INSERT INTO companies (nmls_id, legal_name) VALUES (%s, %s) ON CONFLICT (nmls_id) DO NOTHING` (never overwriting existing company data), then fetch `company_id`. Match on `(company_id, individual_id, start_date, end_date)` using `IS NOT DISTINCT FROM`. Zero -> insert; one -> non-destructive update (`authorization_status`, `is_active`); >1 -> skip and warn.

### Pre-write row validation and non-fatal skipping
Validate `NOT NULL` requirements, allowed `CHECK` enum values (`LEGAL`/`OTHER`/`PRIOR_LEGAL`/`PRIOR_OTHER`, `OTHER_TRADE`/`PRIOR_OTHER_TRADE`/`PRIOR_LEGAL`), and date ordering (`end_date >= start_date`, `expiration_date >= issue_date`) before issuing child SQL. Skip invalid rows and append clear messages to the returned summary dictionary (`inserted`, `updated`, `unchanged`, `skipped`, `warnings`), preventing a single bad child row from aborting an otherwise valid entity transaction. Report non-empty `office_locations` as unsupported/skipped without error.

### Transaction boundary and credential safety
`persist_entity(record, *, database_url=None, connection=None)` accepts either an optional `connection` (making tests and multi-entity reuse simple) or opens a `psycopg` connection using `database_url` / `os.environ["DATABASE_URL"]`. Each entity runs inside `with conn.transaction():` so any unexpected DB error rolls back that entity cleanly. A helper `_redact_error(exc, database_url)` scrubs passwords/URIs from formatted error messages before printing or re-raising.

### Minimal scraper wiring
In `scraping.py`'s `main()`, call `persist_entity(record)` after `parse_entity_html()` returns a record, print the structured save summary, and catch/report persistence errors explicitly per entity (never printing "saved" on failure).

## Risks / Trade-offs

- [Federal registrations currently produce `regulator_name: None`, which violates `individual_licenses.regulator_name NOT NULL`] -> Explicitly skip and warn rather than inventing a regulator name; keep existing extraction intact.
- [Expression-based unique indexes in `004` (`uq_resident_agents_identity`, `uq_company_regulatory_actions_identity`) require exact expression matching in `ON CONFLICT (...)`] -> Match the exact `COALESCE(...)` expressions from `004_company_nmls_details.sql` and verify against a real Postgres test DB when `TEST_DATABASE_URL` is provided.
- [Live database schema may drift from `migrations/003` and `004`] -> Pre-flight `information_schema.columns` check fails loudly before any write.
- [Individual child tables without unique constraints are vulnerable to concurrent duplicate inserts] -> Acceptable for the single-process standalone scraper; lookup-and-match prevents repeat-run duplicates without schema changes.
- [Credential leakage in tracebacks/logs] -> Redact `DATABASE_URL` and password substrings in error messages; never log connection strings.
- [Testing without a disposable Postgres instance in sandboxed/local runs] -> Write thorough unit tests with fake/recorded cursors in `test_persist_entity.py`, plus opt-in real Postgres integration tests gated on `TEST_DATABASE_URL`.
