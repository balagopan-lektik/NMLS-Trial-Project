# Spec Delta

## Purpose

Enables lossless, normalized PostgreSQL storage for complete NMLS Consumer Access company profiles, including entity attributes, current and prior names, state licenses, license status histories, license-level trade names, registered agents, and company regulatory actions.

## ADDED Requirements

### Requirement: Complete company profile metadata storage
The system SHALL store full NMLS company summary attributes on `companies`, including addresses, contact details, formation details, sponsored MLO count, regulatory action indicator, and branch summary counts, without truncating long trade-name summaries.

#### Scenario: Storing a company with long trade names and full profile fields
- **WHEN** a company profile containing more than 255 characters of combined trade names, street/mailing addresses, email, formation details, and branch summary counts is inserted or updated
- **THEN** all profile fields are persisted on `companies` without truncation and matched uniquely by `nmls_id`

#### Scenario: Preserving intentional column omissions
- **WHEN** the company schema migration is applied to the live database
- **THEN** `companies` does not add `page_title` and `individual_licenses` does not add `issue_date`

### Requirement: Normalized company name history storage
The system SHALL store current trade names, prior trade names, and prior legal names for each company as distinct normalized records classified by name type.

#### Scenario: Storing current and historical company names
- **WHEN** a company has current trade names, prior other trade names, and prior legal names
- **THEN** each name is stored as a separate record linked to the company with its corresponding category (`OTHER_TRADE`, `PRIOR_OTHER_TRADE`, or `PRIOR_LEGAL`) and duplicate `(company, name_type, name)` entries are rejected

### Requirement: Company state license and registration storage
The system SHALL store every state license or registration held by a company, including both active and inactive records, linked to its supervising regulator and designated registered agent.

#### Scenario: Storing active and inactive licenses for a company
- **WHEN** active and inactive state licenses with NMLS license record IDs, license numbers (or null when absent), authorization status, issue date, status, status date, and renewal year are ingested
- **THEN** each license is stored uniquely by its NMLS license record ID and linked to the company, regulator, and registered agent

#### Scenario: Re-ingesting an existing company license
- **WHEN** an existing company license is loaded again with updated status or renewal data
- **THEN** the existing record is updated in place without creating duplicate license rows

### Requirement: License-level trade names storage
The system SHALL store the specific set of trade names authorized under each company state license.

#### Scenario: Storing state-specific trade names per license
- **WHEN** a company state license lists one or more trade names used in that jurisdiction
- **THEN** each `(license, trade_name)` association is stored uniquely without duplicating existing associations

### Requirement: License status history storage
The system SHALL store every historical authorization period reported for a company state license, preserving start date, optional end date, open-ended status label, and authorization flag.

#### Scenario: Storing single-period active and multi-period inactive histories
- **WHEN** an active license reports a `Present` period and an inactive license reports both a prior authorized range and a `Not Currently Authorized` period
- **THEN** every period is stored and linked to the parent company license with exact dates and authorization flags

### Requirement: Shared regulator and registered agent lookup storage
The system SHALL store supervising regulator metadata and designated registered agents for service of process as reusable normalized records referenced by company licenses.

#### Scenario: Deduplicating regulators and registered agents across multiple licenses
- **WHEN** multiple licenses in the same jurisdiction share the same regulator URLs or the same registered agent contact record
- **THEN** the licenses reference a single deduplicated regulator record and a single deduplicated registered agent record

### Requirement: Company regulatory action storage
The system SHALL store company-level regulatory actions with supervising regulator metadata, action type, action date, optional multi-state action ID, docket number, and associated document metadata.

#### Scenario: Storing company regulatory orders
- **WHEN** regulatory actions containing docket numbers, optional multi-state action IDs, and document links are ingested for a company
- **THEN** each regulatory action is stored linked to the company without duplicating identical actions on re-ingestion

### Requirement: Non-destructive compatibility with existing individual tables
The system SHALL extend the database additively without breaking existing `individuals`, `individual_names`, `individual_licenses`, `individual_regulatory_actions`, or `employment_relationships` tables.

#### Scenario: Applying the company schema extension to an existing database
- **WHEN** the migration runs against a database that already contains individual and employment records
- **THEN** all existing individual, employment, and authentication data remains intact and queryable
