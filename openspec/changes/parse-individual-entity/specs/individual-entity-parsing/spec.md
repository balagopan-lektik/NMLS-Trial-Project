# Spec Delta

## Purpose

Defines structured, schema-aligned extraction of NMLS Consumer Access individual entity HTML pages into in-memory dictionaries without performing database persistence.

## ADDED Requirements

### Requirement: Individual page validation
The parser SHALL validate that the provided HTML represents an entity summary page whose NMLS ID matches the requested ID before extracting entity data.

#### Scenario: Missing entity summary
- **WHEN** the HTML does not contain an individual or company summary section
- **THEN** the parser raises a value error identifying the unsupported page

#### Scenario: Mismatched NMLS ID
- **WHEN** the summary NMLS ID differs from the requested NMLS ID
- **THEN** the parser raises a value error reporting both IDs

### Requirement: Individual identity and contact extraction
The parser SHALL extract individual summary attributes using the `Individual` model field names: `nmls_id`, `first_name`, `middle_name`, `last_name`, `display_name`, `phone`, `fax`, `other_names`, `prior_other_names`, `prior_legal_names`, and `has_regulatory_actions`.

#### Scenario: Populated individual summary
- **WHEN** an individual page summary provides name, phone, fax, name history, and regulatory action status
- **THEN** the returned `individual` dictionary contains the corresponding normalized values and `has_regulatory_actions` boolean

#### Scenario: Placeholder or blank summary values
- **WHEN** a summary field is empty or contains a placeholder such as `None` or `Not Provided`
- **THEN** the parser sets that field to `None`

#### Scenario: Name component splitting
- **WHEN** the individual summary displays a full name such as `Jane Q. Doe`
- **THEN** `display_name` preserves the normalized full name and `first_name`, `middle_name`, and `last_name` are populated accordingly

### Requirement: Structured individual name records
The parser SHALL emit a `names` list aligned with `IndividualName` records containing `name` and `name_type` values restricted to `LEGAL`, `OTHER`, `PRIOR_LEGAL`, and `PRIOR_OTHER`.

#### Scenario: Legal and alternate names present
- **WHEN** the summary contains a legal name and comma- or semicolon-delimited other or prior names
- **THEN** `names` includes one `LEGAL` entry for the display name and individual entries with the matching `name_type` for each non-empty alternate or prior name

#### Scenario: No alternate names
- **WHEN** other, prior other, and prior legal name fields are absent or placeholders
- **THEN** `names` contains only the `LEGAL` entry when a display name is present

### Requirement: Federal registration extraction
The parser SHALL extract each federal registration row and its associated details row into structured dictionaries aligned with `IndividualLicense` field names (`license_type`, `license_status`, `license_number`, `original_issue_date`, `expiration_date`), plus supplemental NMLS fields (`authorized_to_conduct_business`, `status_date`, `renewed_through`, `current_representation`, `previous_representation`, `status_history`).

#### Scenario: Federal registration with details and representations
- **WHEN** the federal registration table contains a registration row followed by a details row with current and previous represented companies and status history
- **THEN** the parser returns a structured record with normalized ISO dates, boolean authorization flags, mapped license fields, separated current and previous representations, and status history entries

#### Scenario: Missing federal registration section
- **WHEN** the page does not contain a federal registration table
- **THEN** the parser returns an empty `federal_registrations` list and records a diagnostic warning

### Requirement: State license extraction
The parser SHALL extract each state license row and its associated details row into structured dictionaries aligned with `IndividualLicense` field names (`regulator_name`, `license_type`, `license_status`, `license_number`, `original_issue_date`, `expiration_date`), plus supplemental NMLS fields (`regulator_url`, `complaint_url`, `authorized_to_conduct_business`, `status_date`, `renewed_through`, `current_representation`, `previous_representation`, `status_history`).

#### Scenario: State license with links and status history
- **WHEN** a state license row includes regulator and complaint links and a details row with license attributes and status history
- **THEN** the parser captures the links, mapped license fields, representations, and status history entries including agency and optional temporary authority begin dates

#### Scenario: Missing state license section
- **WHEN** the page does not contain a state license table
- **THEN** the parser returns an empty `state_licenses` list and records a diagnostic warning

### Requirement: Employment relationship and representation extraction
The parser SHALL extract sponsoring and employment history records into `employment_relationships` aligned with `EmploymentRelationship` field names (`company_nmls_id`, `company_legal_name`, `authorization_status`, `is_active`, `start_date`, `end_date`), preserving current versus previous status.

#### Scenario: Current and prior sponsoring companies
- **WHEN** the page contains an employment history section or represented company entries with active and inactive/prior rows
- **THEN** `employment_relationships` includes entries with `is_active` set to `True` for active/current entries and `False` for previous/inactive entries, ISO dates, and company NMLS ID and legal name when present

#### Scenario: Missing company NMLS ID on a representation
- **WHEN** a represented company block does not contain an NMLS ID
- **THEN** the parser keeps the record with `company_nmls_id` set to `None` and appends a diagnostic warning

#### Scenario: No employment history section
- **WHEN** the page does not contain a standalone employment history table
- **THEN** the parser still populates `employment_relationships` from any represented companies found in license/registration details (or an empty list if none exist)

### Requirement: Office location extraction
The parser SHALL extract office location records into `office_locations` when an office locations section is present on the individual page.

#### Scenario: Office locations table present
- **WHEN** the individual page includes an office locations section with rows listing company, office address, or contact details
- **THEN** `office_locations` contains one normalized dictionary per location row with missing values set to `None`

#### Scenario: Office locations section absent
- **WHEN** the individual page does not contain an office locations section
- **THEN** `office_locations` is an empty list without raising an error

### Requirement: Individual regulatory action extraction
The parser SHALL extract regulatory action records into `regulatory_actions` aligned with `IndividualRegulatoryAction` field names (`action_source`, `authority_type`, `action_type`, `issue_date`, `summary`, `source_url`) whenever regulatory action details are present on the page.

#### Scenario: Regulatory action details present
- **WHEN** the page contains a regulatory actions section with one or more action rows or document links
- **THEN** `regulatory_actions` contains structured entries with normalized ISO `issue_date`, action metadata, summary text, and `source_url` when available

#### Scenario: Regulatory actions indicated but unextractable
- **WHEN** the summary reports regulatory actions exist (`has_regulatory_actions` is `True`) but no action rows can be extracted
- **THEN** `regulatory_actions` is empty and the parser appends a diagnostic warning noting that regulatory action details were not extracted

#### Scenario: No regulatory actions
- **WHEN** the summary reports no regulatory actions (`None`)
- **THEN** `has_regulatory_actions` is `False` and `regulatory_actions` is an empty list without adding an action warning

### Requirement: Non-fatal normalization and diagnostic warnings
The parser SHALL normalize dates, boolean indicators, whitespace, and empty tooltip elements while recording non-fatal issues in `warnings` instead of aborting extraction.

#### Scenario: Unrecognized date format
- **WHEN** a date field does not match `MM/DD/YYYY`
- **THEN** the parser sets that date value to `None` and appends an unrecognized-date warning

#### Scenario: Missing details row for a license or registration
- **WHEN** an expandable federal registration or state license row is not followed by its expected details row
- **THEN** the parser preserves the summary row fields and appends a missing-details warning

#### Scenario: Empty tooltip markup
- **WHEN** the HTML contains empty tooltip elements (`span` with `id` starting with `tt`)
- **THEN** the parser ignores their empty text so neighboring labels and values remain cleanly separated

### Requirement: Direct extraction of collapsed HTML details
The scraper SHALL extract entity details directly from the loaded page HTML without requiring interactive expansion of collapsed dropdown controls.

#### Scenario: Collapsed details present in HTML
- **WHEN** license, registration, representation, or status history markup is present in the HTML inside collapsed or hidden elements
- **THEN** the scraper parses those details without clicking dropdown triggers

### Requirement: In-memory output without persistence
The parser SHALL return the structured individual entity record dictionary in memory without writing to any database or modifying backend or frontend state.

#### Scenario: Standalone parsing execution
- **WHEN** the parser is invoked on an individual entity HTML string
- **THEN** it returns the complete dictionary directly and performs no network or database I/O
