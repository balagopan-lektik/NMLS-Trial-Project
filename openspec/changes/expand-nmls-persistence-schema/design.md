# Design

## Context

See `proposal.md` for motivation. Currently:
- `migrations/003_nmls_scraping_schema.sql` and `migrations/004_company_nmls_details.sql` define all NMLS tables as raw PostgreSQL DDL (`managed = False` in `backend/django_service/api/models.py`, with `MIGRATION_MODULES = {"api": None}`).
- The live database already has `individual_licenses.regulator_name` altered to nullable (and `models.py` + `persist_entity.py` reflect that).
- All parsed `COMPANY` fields already have matching columns in `004_company_nmls_details.sql`; only `INDIVIDUAL` fields (`authorized_to_conduct_business`, `status_date`, `renewed_through`, `regulator_url`, `complaint_url`, `status_history`, `office_locations`) are dropped today.
- Every `VARCHAR(N)` column on the NMLS tables risks `StringDataRightTruncation` rolling back an entity transaction.

## Goals / Non-Goals

**Goals:**
- Capture every currently parsed `INDIVIDUAL` and `COMPANY` field with zero silent drops.
- Eliminate fixed-length `VARCHAR(N)` truncation errors across all NMLS tables while keeping typed non-string columns (`DATE`, `BOOLEAN`, `INTEGER`, `SMALLINT`, `BIGINT`, `TIMESTAMPTZ`).
- Keep `migrations/005_expand_nmls_schema.sql` fully idempotent and safe to re-run against both fresh and existing databases.

**Non-Goals:**
- Exposing the new columns/tables in `backend/django_service/api/nmls_queries.py`, `schemas.py`, or the React frontend (deferred to a separate UI/API change).
- Changing `scraping.py` HTML parsing logic.
- Altering `users`, `user_sessions`, or Django-managed `accounts` tables.

## Decisions

### Single idempotent SQL migration (`migrations/005_expand_nmls_schema.sql`)
Create a new migration file wrapped in `BEGIN; ... COMMIT;` instead of editing `003` or `004`.
- *Why*: Matches the existing `003` → `004` convention and lets already-initialized databases upgrade cleanly via `psql`/pgAdmin while also bringing fresh databases to the exact same state (including `ALTER TABLE individual_licenses ALTER COLUMN regulator_name DROP NOT NULL;`).

### Exact `VARCHAR(N)` → `TEXT` conversions (NMLS tables only)
In PostgreSQL, `TEXT` has identical storage/performance to `VARCHAR(N)` and preserves existing `UNIQUE` constraints, `CHECK` constraints, and indexes:
- `individuals`: `nmls_id`, `first_name`, `middle_name`, `last_name`, `phone`, `fax`
- `individual_names`: `name`, `name_type`
- `individual_licenses`: `regulator_name`, `license_type`, `license_status`, `license_number`
- `individual_regulatory_actions`: `action_source`, `authority_type`, `action_type`
- `employment_relationships`: `authorization_status`
- `companies`: `nmls_id`, `legal_name`, `phone`, `fax`, `website`, `toll_free_number`, `email`, `fiscal_year_end`, `formed_in`, `stock_symbol`, `business_structure`
- `company_names`: `name`, `name_type`
- `regulators`: `name`
- `resident_agents`: `company_name`, `agent_name`, `title`, `phone`, `fax`
- `company_licenses`: `license_name`, `license_number`, `license_status`
- `company_license_trade_names`: `trade_name`
- `company_license_status_history`: `end_status_label`
- `company_regulatory_actions`: `regulator_name`, `action_type`, `multi_state_action_id`, `docket_number`, `document_title`

*Note*: `company_licenses.renewed_through` remains `SMALLINT` (parsed as an integer year); `individual_licenses.renewed_through` is added as `TEXT` (parsed as raw string in `scraping.py`).

### New columns and child tables
- `individual_licenses`: `ADD COLUMN IF NOT EXISTS` for:
  - `authorized_to_conduct_business BOOLEAN`
  - `status_date DATE`
  - `renewed_through TEXT`
  - `regulator_url TEXT`
  - `complaint_url TEXT`
- `individual_license_status_history` (`CREATE TABLE IF NOT EXISTS`):
  - `id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY`
  - `individual_license_id BIGINT NOT NULL REFERENCES individual_licenses(id) ON DELETE CASCADE`
  - `agency TEXT`, `start_date DATE`, `end_date DATE`, `end_status_label TEXT`, `authorized_to_conduct_business BOOLEAN`, `temporary_authority_begin_date DATE`
  - `chk_ind_lic_history_dates CHECK (start_date IS NULL OR end_date IS NULL OR end_date >= start_date)`
  - Unique index `uq_ind_lic_status_history_identity` on `(individual_license_id, COALESCE(agency, ''), COALESCE(start_date, DATE '0001-01-01'), COALESCE(authorized_to_conduct_business, FALSE))` (plus `COALESCE(end_status_label, '')`? Actually keep key tight: `(individual_license_id, COALESCE(agency, ''), COALESCE(start_date, DATE '0001-01-01'), COALESCE(authorized_to_conduct_business, FALSE))` — matches `company_license_status_history`'s pattern while supporting nullable `agency` and `start_date`!)
  - Wait: what if `authorized_to_conduct_business` is `NULL` vs `FALSE` on two distinct rows with the same `start_date`? Use `COALESCE(authorized_to_conduct_business::text, '')` (Wait: immutable? `boolean::text` is immutable in Postgres — or simpler, `CASE WHEN authorized_to_conduct_business IS TRUE THEN 1 WHEN authorized_to_conduct_business IS FALSE THEN 0 ELSE -1 END` which is guaranteed `IMMUTABLE` in all Postgres versions!). Let's use `CASE WHEN ...` so index creation can never fail an immutability check.
- `individual_office_locations` (`CREATE TABLE IF NOT EXISTS`):
  - `id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY`
  - `individual_id BIGINT NOT NULL REFERENCES individuals(id) ON DELETE CASCADE`
  - `company_name TEXT`, `company_nmls_id TEXT`, `street_address TEXT`, `city_state_zip TEXT`, `phone TEXT`
  - `created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP`
  - Unique index `uq_individual_office_locations_identity` on `(individual_id, COALESCE(company_name, ''), COALESCE(company_nmls_id, ''), COALESCE(street_address, ''), COALESCE(city_state_zip, ''), COALESCE(phone, ''))`.

### Defaulting missing `action_source` to `"None"`
In `_persist_individual_regulatory_actions()` in `persist_entity.py`, replace the skip check with `action_source = _clean_str(item.get("action_source")) or "None"`. Because `action_source` remains `NOT NULL`, no schema constraint change is needed for this field.

### Non-destructive persistence for new fields/tables
- Update `REQUIRED_SCHEMA` in `persist_entity.py` with the 5 new `individual_licenses` columns and the 2 new tables.
- Extend `_persist_individual_licenses()` to persist and `COALESCE`-merge the 5 new scalar columns, and call `_persist_individual_license_status_history()` using `ON CONFLICT` against `uq_ind_lic_status_history_identity` (non-destructive `COALESCE` on `end_date`, `end_status_label`, `temporary_authority_begin_date`).
- Add `_persist_individual_office_locations()` using `ON CONFLICT` against `uq_individual_office_locations_identity` (`DO NOTHING`, skipping completely empty rows).
- Update `backend/django_service/api/models.py`: convert `CharField` → `TextField` on the matching NMLS models, add the 5 fields to `IndividualLicense`, and add unmanaged models `IndividualLicenseStatusHistory` and `IndividualOfficeLocation`.

## Risks / Trade-offs

- [B-tree index row size limit (~2.7 KB) if an indexed `TEXT` column ever receives a multi-kilobyte string] -> Unlikely for IDs/regulator names/office addresses; if it ever happens, Postgres surfaces it explicitly in that entity's transaction without affecting other entities.
- [Migration `005` is NOT executed by Django `manage.py migrate`] -> Document clearly in `README.md` that operators must run `migrations/005_expand_nmls_schema.sql` directly against PostgreSQL before running `scraping.py`.
- [Existing `individual_license_status_history` index key omits `end_date`/`end_status_label`, matching `company_license_status_history`'s convention] -> If an open status later closes with an `end_date`, it updates that row in place cleanly rather than creating a duplicate.
- [Existing `test_persist_entity.py` fakes need updating for the new `REQUIRED_SCHEMA` columns/tables and `"None"` `action_source` behavior] -> Keep `FakeConnection` faithful to the SQL `ON CONFLICT` targets and add opt-in `TEST_DATABASE_URL` assertions covering migration `005`.

## Migration Plan

1. Back up the target PostgreSQL database.
2. Apply `migrations/005_expand_nmls_schema.sql` directly via `psql` or pgAdmin (safe to re-run).
3. Run `test_persist_entity.py` against a disposable PostgreSQL DB (`TEST_DATABASE_URL`) containing `003`, `004`, and `005`.
4. To roll back code, revert the commit; the added columns/tables and widened `TEXT` columns remain backward-compatible with older application reads (`nmls_queries.py` ignores unknown columns/tables).
