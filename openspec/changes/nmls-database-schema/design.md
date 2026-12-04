# Design

## Context

See proposal.md. We need to create a professional PostgreSQL schema for NMLS scraped data following our database exploration.

## Goals / Non-Goals

**Goals:**
- Provide clean table creation DDL script in `migrations/003_nmls_scraping_schema.sql`.
- Support individuals, companies, employment relationships, licenses, and regulatory actions.

**Non-Goals:**
- Implementing ORM repository code in this specific planning phase.

## Decisions

### 1. Separate Individuals and Companies Tables
- **Decision:** Use `individuals` and `companies` tables keyed by `nmls_id VARCHAR(50) PRIMARY KEY`.
- **Rationale:** Matches NMLS domain terminology and keeps domain-specific fields clean.

### 2. Global Employment Junction Table
- **Decision:** Use `employment_relationships` referencing both `companies(nmls_id)` and `individuals(nmls_id)`.
- **Rationale:** Avoids employee list arrays in company columns and supports efficient bi-directional querying.
