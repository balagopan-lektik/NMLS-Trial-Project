# Proposal

## Why

Both `INDIVIDUAL` and `COMPANY` pages are now parsed into model-aligned in-memory dictionaries in `scraping.py`, but nothing saves them to PostgreSQL. Adding a separate persistence module lets the standalone scraper store scraped entity records in the existing application database safely across repeated scrapes, without altering the schema or coupling the scraper to Django.

## What Changes

- Add a standalone `persist_entity.py` module using direct `psycopg` v3 and `DATABASE_URL` (no Django boot, no schema migrations) to persist both `INDIVIDUAL` and `COMPANY` dictionaries returned by `parse_entity_html()`.
- Verify PostgreSQL configuration and required table/column compatibility before writing, raising explicit errors without leaking credentials.
- Persist supported records in one transaction per entity using non-destructive upserts (`COALESCE` preserves existing values when a later scrape omits them) and skip/report unsupported, incomplete, invalid, or ambiguous rows instead of silently saving bad data or duplicating child records.
- Handle schema constraints directly:
  - `COMPANY` tables (`companies`, `company_names`, `regulators`, `resident_agents`, `company_licenses`, `company_license_trade_names`, `company_license_status_history`, `company_regulatory_actions`) use PostgreSQL `ON CONFLICT` against their existing unique constraints/indexes.
  - `INDIVIDUAL` child tables (`individual_names`, `individual_licenses`, `individual_regulatory_actions`, `employment_relationships`) lack unique constraints in the existing schema, so they use conservative lookup-and-match deduplication with skip-and-warn on ambiguous matches.
  - For `employment_relationships`, insert a minimal `companies` stub row (`ON CONFLICT (nmls_id) DO NOTHING`) only when both `company_nmls_id` and `company_legal_name` are present; otherwise warn and skip the row.
  - Report parser-only fields/sections without matching schema columns (`display_name` and `has_regulatory_actions` on `individuals`, and `office_locations`) explicitly without failing.
- Wire `scraping.py`'s `main()` loop to call `persist_entity.py` for scraped records and print a structured save summary (counts inserted/updated/skipped, warnings, and errors).
- Add `psycopg[binary]` and `python-dotenv` to `requirements-scraper.txt` so the scraper-only environment can run persistence.
- Add unit tests (mocked/fake connections) and opt-in PostgreSQL integration test guidance, and update `README.md`.

## Capabilities

### New Capabilities
- `scraped-entity-persistence`: Validate schema compatibility and persist parsed `INDIVIDUAL` and `COMPANY` NMLS entity dictionaries into existing PostgreSQL tables safely and idempotently across repeated scrapes.

### Modified Capabilities
None.

## Impact

- New file: `persist_entity.py` (database configuration, schema check, mapping, transactional persistence, and reporting)
- New test file: `test_persist_entity.py` (unit tests with fake/mocked psycopg cursors + optional isolated PostgreSQL integration tests gated by an env var)
- Modified files: `scraping.py` (`main()` persistence call and reporting), `requirements-scraper.txt` (`psycopg[binary]`, `python-dotenv`), `README.md` (DB env var, backup guidance, and save behavior)
- Existing PostgreSQL tables defined by `migrations/003_nmls_scraping_schema.sql` and `migrations/004_company_nmls_details.sql` (no schema changes, no Django backend or frontend edits, no changes to parsing or CAPTCHA logic)
