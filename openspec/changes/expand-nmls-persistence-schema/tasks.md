# Tasks

## 1. SQL Migration and Unmanaged Django Models

- [x] 1.1 Create idempotent `migrations/005_expand_nmls_schema.sql` converting all NMLS `VARCHAR(N)` columns to `TEXT` (leaving `users`/`user_sessions` untouched), ensuring `individual_licenses.regulator_name` is nullable (`DROP NOT NULL`), adding `authorized_to_conduct_business`, `status_date`, `renewed_through`, `regulator_url`, and `complaint_url` to `individual_licenses`, and creating `individual_license_status_history` and `individual_office_locations` with their immutable coalesced unique indexes; verify syntax, idempotent re-run clauses (`IF NOT EXISTS` / `DROP NOT NULL`), and exact column alignment with `design.md`.
- [x] 1.2 Update `backend/django_service/api/models.py` to change NMLS `CharField` fields to `TextField`, add the 5 new fields on `IndividualLicense`, and add unmanaged models `IndividualLicenseStatusHistory` and `IndividualOfficeLocation`; verify Django model checks pass (`python backend\django_service\manage.py check` with isolated settings) and `accounts` / auth models remain unchanged.

## 2. Persistence Updates and Unit Tests

- [x] 2.1 Update `persist_entity.py` to expand `REQUIRED_SCHEMA` with the new columns and tables, default missing/blank `individual_regulatory_actions.action_source` to `"None"` instead of skipping, persist and `COALESCE`-merge the 5 new `individual_licenses` columns, upsert `individual_license_status_history` via its coalesced unique index, and insert/deduplicate `individual_office_locations` instead of skipping as unsupported.
- [x] 2.2 Update `test_persist_entity.py` (`FakeConnection` + tests) to cover missing `action_source` defaulting to `"None"`, new individual license metadata preservation, status history insert/update/repeat deduplication, office location insert/repeat/empty handling, long string values exceeding legacy `VARCHAR(N)` limits, and expanded `REQUIRED_SCHEMA` failure checks, plus opt-in `TEST_DATABASE_URL` checks for migration `005`; verify unit tests pass (`.\.venv\Scripts\python.exe -m unittest test_scraping.py test_persist_entity.py`).

## 3. Documentation and Diff Check

- [x] 3.1 Update `README.md` (and `backend/README.md` if migration numbers are listed) to note that `migrations/005_expand_nmls_schema.sql` must be applied directly to PostgreSQL after `003` and `004`, and confirm `git diff` leaves `scraping.py`, `nmls_queries.py`, `schemas.py`, frontend files, and auth tables untouched.

## Workflow follow-up

- Back up the target PostgreSQL database and apply `migrations/005_expand_nmls_schema.sql` directly via `psql` or pgAdmin (Django `manage.py migrate` does not run it).
- Run `test_persist_entity.py` against a disposable PostgreSQL DB with `TEST_DATABASE_URL` set and migrations `003`, `004`, and `005` applied.
- Optional Job 2 later: expose the newly saved individual license extras, status history, and office locations in `nmls_queries.py`, `schemas.py`, and the React frontend.
