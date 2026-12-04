# Tasks

## 1. Company Schema Migration

- [x] 1.1 Create `migrations/004_company_nmls_details.sql` wrapped in a transaction that widens `companies.trade_name` to `TEXT`, adds the extended company profile columns (omitting `page_title` and leaving `individual_licenses` unchanged without `issue_date`), and creates `company_names`, `regulators`, `resident_agents`, `company_licenses`, `company_license_trade_names`, `company_license_status_history`, and `company_regulatory_actions` with all foreign keys, `COALESCE`-safe uniqueness indexes, and lookup indexes. Verify the SQL applies cleanly twice in a row against PostgreSQL without errors.
- [x] 1.2 Document how to apply `migrations/004_company_nmls_details.sql` in `README.md` alongside the existing migration instructions, and verify the documented commands match the migration file path and table names.

## 2. Verification and Idempotent Load Check

- [x] 2.1 Add an automated database verification test (using `node:test` against the test database configured in `.env.test`) that applies `migrations/004_company_nmls_details.sql`, asserts `companies.page_title` and `individual_licenses.issue_date` are not added, inserts a representative company profile with >255-char `trade_name`, current/prior names, active and inactive licenses with status history, license trade names, shared regulators/agents, and regulatory actions twice, and verifies exact deduplicated row counts and that existing `individuals` and `employment_relationships` queries remain intact. Run `npm test` and confirm all tests pass.
