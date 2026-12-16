# Proposal

## Why

The current PostgreSQL `companies` table only stores basic contact metadata (NMLS ID, legal name, a single `VARCHAR(255)` trade name, phone, fax, and website) and has no child tables for company-level NMLS disclosures. Because NMLS Consumer Access company pages contain rich entity attributes, multiple current and historical names, state licenses with status histories, license-level trade names, registered agents for service of process, and regulatory actions, the current database cannot store complete scraped company profiles without dropping most of the data or overflowing `trade_name`.

## What Changes

- Extend the existing `companies` table additively to hold full NMLS company profile fields (street/mailing addresses, toll-free number, email, sponsored MLO count, fiscal year end, state/country of formation, date formed, stock symbol, business structure, regulatory actions flag, branch summary counts, and branches URL) and widen `trade_name` from `VARCHAR(255)` to `TEXT`.
- Preserve intentional omissions in the live database: do not re-add `page_title` on `companies` or `issue_date` on `individual_licenses`, and leave `individuals`, `individual_names`, `individual_licenses`, `individual_regulatory_actions`, and `employment_relationships` untouched.
- Add normalized lookup and parallel company child tables (`regulators`, `resident_agents`, `company_names`, `company_licenses`, `company_license_trade_names`, `company_license_status_history`, and `company_regulatory_actions`) with foreign keys, uniqueness constraints, and indexes to support lossless, idempotent company ingestion.
- Defer per-branch row storage (`company_branches`) until the separate NMLS branches page is scraped, storing branch active/inactive counts and link metadata on `companies` for now.

## Capabilities

### New Capabilities
- `company-nmls-storage`: Store complete NMLS Consumer Access company profiles, current/prior names, state licenses and registrations, license-level trade names, license status histories, registered agents, and company regulatory actions in PostgreSQL.

### Modified Capabilities
<!-- None: no durable specs currently exist under openspec/specs/. -->

## Impact

- New additive PostgreSQL migration `migrations/004_company_nmls_details.sql`.
- No breaking changes to existing `individuals`, `individual_*`, `employment_relationships`, `users`, or `user_sessions` tables.
- Downstream scrapers and future RBAC data-access routes gain a normalized, idempotent company schema ready for querying and role-based scoping.
