# Proposal

## Why

We have completed the scraping pipeline architecture and discussed the relational data structure required for NMLS entity profiles. We now need to design and implement a professional PostgreSQL database schema (`individuals`, `companies`, `employment_relationships`, `individual_licenses`, `regulatory_actions`) to support storing scraped entity records.

## What Changes

- Create a new migration file `migrations/003_nmls_scraping_schema.sql` defining normalized relational tables for individuals, companies, employment relationships, licenses, and regulatory actions.
- Ensure proper foreign key constraints, cascading deletes, and indexes for efficient queries.

## Capabilities

### New Capabilities
- `nmls-database-storage`: Relational database storage schema for NMLS individual and company profiles, licenses, and employment history.

### Modified Capabilities
- None.

## Impact

- New migration file in `migrations/`.
- No disruption to existing `users` table or auth app functionality.
