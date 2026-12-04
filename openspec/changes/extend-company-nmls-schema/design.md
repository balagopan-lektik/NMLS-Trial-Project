# Design

## Context

See `proposal.md` for motivation. The live PostgreSQL database currently implements a normalized schema for individuals (`individuals`, `individual_names`, `individual_licenses`, `individual_regulatory_actions`) linked to a minimal `companies` table via `employment_relationships`. Two columns from `migrations/003_nmls_scraping_schema.sql` (`companies.page_title` and `individual_licenses.issue_date`) were intentionally dropped in the live database and must remain omitted.

## Goals / Non-Goals

**Goals:**
- Capture 100% of structured data present on NMLS Consumer Access Company pages via an additive migration (`migrations/004_company_nmls_details.sql`).
- Keep all writes idempotent so re-scraping a company safely updates existing records instead of duplicating rows.
- Preserve exact compatibility with existing `individuals`, `individual_*`, `employment_relationships`, `users`, and `user_sessions` tables.

**Non-Goals:**
- Unifying `individuals` and `companies` into polymorphic `entities` tables.
- Scraping or storing individual branch rows from the separate `/EntityDetails.aspx/Branches/<nmls_id>` endpoint (only branch counts and URL are captured here).
- Implementing scraper ingestion code or Express authorization routes in this schema change.

## Decisions

### 1. Parallel `company_*` child tables (Option A) instead of unified polymorphic tables
- **Decision:** Keep `individuals` and `individual_*` untouched and introduce parallel `company_names`, `company_licenses`, `company_license_trade_names`, `company_license_status_history`, and `company_regulatory_actions` tables referencing `companies(id)` with `ON DELETE CASCADE`.
- **Rationale:** Matches the existing database conventions, preserves strict foreign key integrity, accommodates company-only fields (`renewed_through`, `resident_agent_id`, `multi_state_action_id`, `docket_number`), and maps cleanly to future `company` vs `individual` RBAC policies.
- **Alternative considered:** Unified `entities` + `entity_licenses` / `entity_regulatory_actions` tables. Rejected because it requires migrating existing working tables and creates sparse columns or polymorphic FKs without native referential integrity.

### 2. Shared lookup tables for `regulators` and `resident_agents`
- **Decision:** Normalize supervising regulators (`name`, `home_url`, `complaint_url`) into `regulators` and Service of Process agents (`company_name`, `agent_name`, `title`, `address`, `phone`, `fax`) into `resident_agents`, referenced via foreign keys from `company_licenses`.
- **Rationale:** On a single large company profile (e.g., 184 licenses), only ~59 distinct regulators and ~54 distinct agents appear. Deduplicating them avoids 3x+ row repetition and keeps updates consistent. Because agent columns are nullable (`agent_name`, `fax`), uniqueness is enforced with a functional unique index using `COALESCE(..., '')`.
- **Alternative considered:** Inlining regulator URLs and agent contact fields onto every `company_licenses` row. Rejected due to high duplication across multi-OTN state licenses.

### 3. Widen `companies.trade_name` to `TEXT` and extend `companies` additively
- **Decision:** `ALTER TABLE companies ALTER COLUMN trade_name TYPE TEXT` and add `street_address`, `mailing_address`, `toll_free_number`, `email`, `sponsored_mlos`, `fiscal_year_end`, `formed_in`, `date_formed`, `stock_symbol`, `business_structure`, `has_regulatory_actions`, `active_branch_count`, `inactive_branch_count`, and `branches_url` with `ADD COLUMN IF NOT EXISTS`.
- **Rationale:** Real company trade-name lists already approach or exceed 255 characters (e.g., 214 chars for 10 trade names). Widening to `TEXT` in PostgreSQL is a metadata-only change with no table rewrite and prevents ingestion failures, while `company_names` provides normalized per-name querying.
- **Constraint respected:** Do not add `companies.page_title` or `individual_licenses.issue_date`.

### 4. Key `company_licenses` by `nmls_license_record_id`
- **Decision:** Store the NMLS internal license detail ID (`licenseDetails_<id>`) in `company_licenses.nmls_license_record_id BIGINT NOT NULL UNIQUE`.
- **Rationale:** State license numbers are frequently `NULL` (`None`) or duplicated across multiple Other Trade Name (OTN) licenses for the same regulator (e.g., `ML3030` across 7 Massachusetts rows, or `AK3030-4` reused across an active and a surrendered row). `nmls_license_record_id` is the only stable unique natural key for idempotent upserts.

### 5. Explicit `end_status_label` on `company_license_status_history`
- **Decision:** Store `start_date DATE NOT NULL`, `end_date DATE`, `end_status_label VARCHAR(100)`, and `authorized_to_conduct_business BOOLEAN NOT NULL`.
- **Rationale:** NMLS displays `'Present'` or `'Not Currently Authorized'` in the End column for open-ended periods. Separating `end_date` (nullable `DATE`) from `end_status_label` keeps date range queries strongly typed while preserving exact source semantics.

## Risks / Trade-offs

- [Composite uniqueness on `company_regulatory_actions` uses nullable `docket_number` or `action_date`] -> In PostgreSQL, standard `UNIQUE` treats `NULL` values as distinct; use `NULLS NOT DISTINCT` (PostgreSQL 15+) or a `COALESCE`-based unique index so re-runs never duplicate actions lacking a docket number.
- [Source NMLS data contains literal typos (e.g., `Registred Agent`, `Consent to Prder`)] -> Store verbatim strings in the database and handle display normalization in the application layer if needed, preventing silent lookup mismatches during deduplication.
- [`trade_name` summary column on `companies` duplicates normalized `company_names` rows] -> Retain `companies.trade_name` for backwards compatibility with existing queries, while treating `company_names` as the canonical source for filtering/searching by trade name.

## Migration Plan

1. Create additive migration `migrations/004_company_nmls_details.sql` wrapped in `BEGIN; ... COMMIT;` using `IF NOT EXISTS` guards so it is safe to inspect and apply on top of the current live schema.
2. Apply the migration to a test/dev database first and verify existing `individuals` and `employment_relationships` queries continue to pass.
3. Verify idempotency by loading a full NMLS company dataset twice and asserting exact row counts across all tables.
4. Rollback: drop the newly added `company_*`, `resident_agents`, and `regulators` tables and drop the added `companies` columns if reverting before production data depends on them (existing `individuals` and `employment_relationships` remain unaffected).
