# Proposal

## Why

The scraper already extracts individual license metadata, status histories, and office locations, but the current PostgreSQL schema drops those fields and enforces `VARCHAR(N)` limits that can reject long scraped values and roll back an entire entity. Missing `action_source` values on individual regulatory actions also cause valid rows to be skipped instead of stored. Expanding the NMLS schema and persistence layer ensures no supported scraped information is discarded.

## What Changes

- Add an idempotent SQL migration (`migrations/005_expand_nmls_schema.sql`) for the existing PostgreSQL NMLS tables (applied directly to PostgreSQL, not via Django `manage.py migrate`):
  - Convert all `VARCHAR(N)` columns across the NMLS scraping tables (from `003` and `004`) to `TEXT` so arbitrarily long scraped values are stored without truncation; leave auth/legacy tables (`users`, `user_sessions`) untouched.
  - Ensure `individual_licenses.regulator_name` is idempotently nullable (`DROP NOT NULL`) so the migration reproduces the live schema.
  - Add missing columns on `individual_licenses`: `authorized_to_conduct_business`, `status_date`, `renewed_through`, `regulator_url`, and `complaint_url`.
  - Add `individual_license_status_history` (with a coalesced unique index for idempotent upserts) for individual license/registration status histories including `agency` and `temporary_authority_begin_date`.
  - Add `individual_office_locations` (with a coalesced unique index for idempotent upserts) for individual office location records.
- Confirm company tables already store all currently extracted company fields; company schema changes are limited to converting `VARCHAR(N)` columns to `TEXT`.
- Update `backend/django_service/api/models.py` (`managed = False` NMLS models) to mirror the `TEXT` columns, the 5 new `IndividualLicense` fields, and the 2 new models (`IndividualLicenseStatusHistory`, `IndividualOfficeLocation`).
- Update `persist_entity.py`:
  - Record missing `individual_regulatory_actions.action_source` as `"None"` instead of skipping the row.
  - Persist individual license extras, `individual_license_status_history`, and `individual_office_locations` idempotently within the per-entity transaction.
  - Update `REQUIRED_SCHEMA` to validate the new columns and tables before writing.
- Update `test_persist_entity.py` to cover `"None"` defaulting, new individual tables/columns, long text values, idempotent repeats, and schema-check updates.

## Capabilities

### New Capabilities
- `nmls-schema-completeness`: Persist complete scraped individual and company data without discarding missing `action_source` rows, individual license metadata/history, office locations, or long text values exceeding `VARCHAR(N)` limits.

### Modified Capabilities
None.

## Impact

- New file: `migrations/005_expand_nmls_schema.sql` (must be executed directly against PostgreSQL with `psql`/pgAdmin; Django migrations do not manage NMLS tables)
- Modified files: `backend/django_service/api/models.py`, `persist_entity.py`, `test_persist_entity.py`, and `README.md` (mentioning migration `005` alongside `003`/`004`)
- Out of scope: API query/schema changes (`nmls_queries.py`, `schemas.py`), React frontend UI changes, HTML parsing changes in `scraping.py`, and auth/legacy tables (`users`, `user_sessions`, `accounts`).
