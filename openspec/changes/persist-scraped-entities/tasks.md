# Tasks

## 1. Dependencies, Configuration, and Schema Check

- [x] 1.1 Add `psycopg[binary]` and `python-dotenv` to `requirements-scraper.txt`, and verify the file lists all scraper + persistence dependencies without adding Django.
- [x] 1.2 Create `persist_entity.py` with `DATABASE_URL` loading, password-redacting error formatting (`_redact_error`), pre-flight `information_schema.columns` compatibility check (`SchemaCompatibilityError`), and structured save-summary helpers; verify missing config, missing table/column, and credential-redaction behavior with unit tests in `test_persist_entity.py`.

## 2. Individual Entity Persistence

- [x] 2.1 Implement transactional `INDIVIDUAL` persistence in `persist_entity.py` (`individuals` `ON CONFLICT` non-destructive upsert ignoring `display_name`/`has_regulatory_actions`, `individual_names`, `individual_licenses`, `individual_regulatory_actions`, `employment_relationships` with minimal `companies` stub on `company_nmls_id` + `company_legal_name`, pre-write `NOT NULL`/`CHECK`/date-order validation, ambiguous-match skipping, and `office_locations` unsupported reporting); verify insert, repeat-run deduplication, omitted-field preservation, invalid/ambiguous row skipping, company stub vs. skip, and rollback behavior with unit tests in `test_persist_entity.py`.

## 3. Company Entity Persistence

- [x] 3.1 Implement transactional `COMPANY` persistence in `persist_entity.py` using exact `ON CONFLICT` targets matching `migrations/004_company_nmls_details.sql` (`companies`, `company_names`, `regulators`, `resident_agents`, `company_licenses`, `company_license_trade_names`, `company_license_status_history`, `company_regulatory_actions`) with non-destructive updates and pre-write validation; verify full save, idempotent repeat, omitted-field preservation, invalid child row skipping, and rollback behavior with unit tests in `test_persist_entity.py`.

## 4. Scraper Wiring, Documentation, and Verification

- [x] 4.1 Wire `scraping.py`'s `main()` loop to call `persist_entity(record)` per parsed entity and print the save outcome summary (inserted/updated/unchanged/skipped/warnings) or redacted failure error without claiming failed saves succeeded; add unit tests covering both success and failure reporting, and update `README.md` with `DATABASE_URL`, backup guidance, and persistence behavior.
- [x] 4.2 Add opt-in PostgreSQL integration tests in `test_persist_entity.py` gated by `TEST_DATABASE_URL` (skipped cleanly when unset) covering real `ON CONFLICT` index matching for both entity types, then run `.\.venv\Scripts\python.exe -m unittest test_scraping.py test_persist_entity.py` and confirm `git diff` touches only the intended files (no migrations, backend, or frontend edits).

## Workflow follow-up

- Run `test_persist_entity.py` against a disposable PostgreSQL database with `TEST_DATABASE_URL` set (containing `003_nmls_scraping_schema.sql` and `004_company_nmls_details.sql`) before writing to the application database.
- Back up existing data before running `scraping.py` against the live application database.
- Archive `parse-individual-entity`, `parse-company-entity`, and `persist-scraped-entities` once reviewed.
