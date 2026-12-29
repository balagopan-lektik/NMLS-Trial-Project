# Spec Delta

## Purpose

Ensures the NMLS database schema and standalone persistence layer retain all currently parsed individual and company fields without dropping missing regulatory action sources, individual license details, office locations, or long text values.

## ADDED Requirements

### Requirement: Missing regulatory action source defaults to None
The persistence layer SHALL store individual regulatory action rows whose scraped `action_source` is absent or blank by recording the literal string `"None"` instead of skipping the row.

#### Scenario: Regulatory action without source
- **WHEN** an individual regulatory action payload has `action_source` set to `None` or whitespace
- **THEN** persistence stores the row with `action_source` equal to `"None"` and does not skip it

#### Scenario: Regulatory action with explicit source
- **WHEN** an individual regulatory action payload provides a non-empty `action_source`
- **THEN** persistence stores that source value unchanged

### Requirement: Individual license supplemental metadata storage
The schema and persistence layer SHALL store individual license supplemental fields (`authorized_to_conduct_business`, `status_date`, `renewed_through`, `regulator_url`, and `complaint_url`) without discarding them during saves.

#### Scenario: Individual license with supplemental metadata
- **WHEN** a state license or federal registration payload includes authorization flag, status date, renewed-through text, regulator URL, and complaint URL
- **THEN** those values are stored on the matching individual license record and preserved when omitted on a later scrape

#### Scenario: Nullable regulator name supported
- **WHEN** the migration script is executed on a fresh or existing database
- **THEN** individual license records accept `NULL` for `regulator_name` so federal registrations remain storable

### Requirement: Individual license status history persistence
The schema and persistence layer SHALL store individual license and registration status history entries (including `agency`, `start_date`, `end_date`, `end_status_label`, `authorized_to_conduct_business`, and `temporary_authority_begin_date`) without duplicating rows across repeated scrapes.

#### Scenario: Save and repeat status history entries
- **WHEN** an individual license includes status history entries and the same entity is persisted twice
- **THEN** the first run inserts the entries linked to that license and the second run reuses or updates them without creating duplicates

### Requirement: Individual office location persistence
The schema and persistence layer SHALL store individual office location entries (`company_name`, `company_nmls_id`, `street_address`, `city_state_zip`, and `phone`) in a dedicated table instead of skipping them as unsupported.

#### Scenario: Office locations present and repeated
- **WHEN** an individual payload contains office location rows and is persisted twice
- **THEN** the rows are stored on the first run and reused without duplicates on the second run

#### Scenario: Office locations empty or absent
- **WHEN** an individual payload has no office locations
- **THEN** persistence succeeds without inserting rows or emitting an unsupported-section warning

### Requirement: Unrestricted text storage across NMLS string columns
The schema SHALL use unbounded `TEXT` rather than fixed-length `VARCHAR(N)` for string columns across all NMLS entity and child tables so long scraped values are retained without truncation errors.

#### Scenario: Long scraped string value persisted
- **WHEN** a scraped entity or child record contains a string longer than legacy `VARCHAR(N)` limits (such as a 300-character legal name or trade name)
- **THEN** the value is stored in full without truncation or transaction rollback

#### Scenario: Authentication tables left unchanged
- **WHEN** the schema expansion migration is applied
- **THEN** authentication and legacy session tables are not altered

### Requirement: Idempotent schema migration and model alignment
The repository SHALL provide a repeatable SQL migration script reproducing all new tables, columns, indexes, and `TEXT` column conversions, with corresponding unmanaged Django model definitions kept in sync.

#### Scenario: Rerun migration safely
- **WHEN** the migration SQL script is executed more than once against the same PostgreSQL database
- **THEN** it completes without error and leaves tables, columns, indexes, and existing data intact

#### Scenario: Schema validation checks expanded structure
- **WHEN** persistence runs against a database missing any new column or table introduced by the expansion
- **THEN** pre-flight schema verification fails explicitly naming the missing object before executing writes
