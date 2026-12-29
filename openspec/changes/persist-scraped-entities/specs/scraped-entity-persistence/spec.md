# Spec Delta

## Purpose

Persists parsed NMLS Consumer Access individual and company entity records into the existing application database safely, idempotently, and transactionally without modifying database schemas.

## ADDED Requirements

### Requirement: Database configuration and schema compatibility validation
The persistence layer SHALL verify database configuration and confirm that required tables and columns exist before executing writes, raising explicit errors without exposing credentials.

#### Scenario: Missing database configuration
- **WHEN** persistence is invoked without a configured database connection string
- **THEN** it raises an explicit configuration error before attempting a connection

#### Scenario: Incompatible or missing schema objects
- **WHEN** any required entity or child table or column is missing in the target database
- **THEN** persistence fails with an explicit error naming the missing table or column and performs no writes or schema changes

#### Scenario: Credential redaction in error reporting
- **WHEN** a connection or persistence error is raised or formatted for output
- **THEN** database credentials and passwords are not included in the error message or summary

### Requirement: Transactional per-entity persistence
The persistence layer SHALL write each scraped entity and its supported related records inside a single transaction, rolling back all changes for that entity if an unexpected database error occurs.

#### Scenario: Successful entity save commits atomically
- **WHEN** a valid individual or company record is persisted with no database errors
- **THEN** the entity row and all persisted child rows commit together and a structured summary is returned

#### Scenario: Database failure rolls back entity writes
- **WHEN** a database error occurs while writing a child record for an entity
- **THEN** the transaction rolls back so neither the parent update nor earlier child writes for that entity remain committed, and the failure is surfaced to the caller

### Requirement: Non-destructive parent entity upserts
The persistence layer SHALL identify parent entities by entity type and NMLS ID and preserve existing non-null stored fields when a later scrape omits them or provides `None`.

#### Scenario: Repeated scrape with omitted fields
- **WHEN** an individual or company already exists with populated contact or metadata fields and a later scrape supplies `None` for those fields
- **THEN** existing stored values are retained while newly supplied non-null values are applied

#### Scenario: Unsupported parser-only fields ignored safely
- **WHEN** an individual payload includes fields without matching columns in the database schema
- **THEN** those fields are ignored without failing the parent entity write

### Requirement: Individual child record persistence and deduplication
The persistence layer SHALL persist supported individual name, license, regulatory action, and employment records without duplicating rows on repeated scrapes, and SHALL skip and report records that are incomplete, invalid, or ambiguously matched.

#### Scenario: Repeat scrape preserves existing individual child rows
- **WHEN** the same individual payload is persisted twice in succession
- **THEN** matching name, license, regulatory action, and employment rows are reused or updated rather than duplicated, and previously stored rows absent from the later scrape are retained

#### Scenario: Incomplete or invalid individual child row skipped
- **WHEN** an individual license lacks a required regulator name, a regulatory action lacks a required action source, or a row violates date ordering constraints
- **THEN** that row is skipped, a warning is recorded in the save summary, and other valid rows for the individual still persist

#### Scenario: Ambiguous child match skipped
- **WHEN** more than one existing row matches the lookup key for an individual license, regulatory action, or employment relationship
- **THEN** persistence skips updating or inserting that record and records a diagnostic warning

#### Scenario: Unsupported individual sections reported
- **WHEN** an individual payload includes non-empty office location entries
- **THEN** persistence does not alter the schema, skips saving those rows, and records a notice in the save summary

### Requirement: Employment relationship company resolution
The persistence layer SHALL link each valid individual employment relationship to the referenced company record, creating a minimal company placeholder only when both company NMLS ID and legal name are available.

#### Scenario: Referenced company already exists
- **WHEN** an employment relationship references a company NMLS ID already stored in the database
- **THEN** it links to the existing company record without overwriting any of that company's stored attributes

#### Scenario: Referenced company missing with complete identity
- **WHEN** an employment relationship references a company NMLS ID not yet stored and includes a company legal name
- **THEN** persistence creates a minimal company record using that NMLS ID and legal name and links the employment relationship to it

#### Scenario: Referenced company lacks required identity
- **WHEN** an employment relationship is missing either the company NMLS ID or the company legal name
- **THEN** persistence skips that employment relationship and records a warning in the save summary

### Requirement: Company and related record persistence
The persistence layer SHALL persist company records together with supported company names, regulators, resident agents, licenses, license trade names, license status histories, and regulatory actions using existing unique keys without duplicating rows across repeated scrapes.

#### Scenario: Full company save and idempotent repeat
- **WHEN** a company payload containing names, licenses (with regulator, resident agent, trade names, and status history), and regulatory actions is persisted twice
- **THEN** the second run reuses existing records and updates non-null fields without creating duplicate rows or deleting previously stored child records

#### Scenario: Incomplete or invalid company child row skipped
- **WHEN** a company license lacks a required license record ID, regulator name, license name, or authorization flag, a status history entry lacks a start date or authorization flag or has invalid dates, or a regulatory action lacks a regulator name or action type
- **THEN** that row is skipped, a warning is recorded in the save summary, and remaining valid rows still persist

### Requirement: Scraper persistence integration and outcome reporting
The standalone scraper SHALL invoke persistence for each successfully parsed entity record and report the save outcome, counts, skipped items, warnings, and errors explicitly without claiming failed saves succeeded.

#### Scenario: Successful scrape and save
- **WHEN** the scraper parses an individual or company entity and persistence succeeds
- **THEN** the scraper prints a summary showing the entity type, NMLS ID, saved/updated/skipped counts, and any warnings

#### Scenario: Failed save reported explicitly
- **WHEN** persistence fails for an entity due to configuration, schema, or database errors
- **THEN** the scraper reports the failure clearly without credentials and continues according to error handling rather than reporting the record as saved
