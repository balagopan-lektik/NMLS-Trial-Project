# Spec Delta

## Purpose

Defines structured, schema-aligned extraction of NMLS Consumer Access company entity HTML pages into in-memory dictionaries without performing database persistence.

## ADDED Requirements

### Requirement: Company page validation
The parser SHALL validate that the provided HTML represents an entity summary page whose NMLS ID matches the requested ID before extracting company data.

#### Scenario: Missing entity summary
- **WHEN** the HTML does not contain an individual or company summary section
- **THEN** the parser raises a value error identifying the unsupported page

#### Scenario: Mismatched NMLS ID
- **WHEN** the summary NMLS ID differs from the requested NMLS ID
- **THEN** the parser raises a value error reporting both IDs

### Requirement: Company profile metadata extraction
The parser SHALL extract company summary attributes into a `company` dictionary using the `Company` model field names (`nmls_id`, `legal_name`, `trade_name`, `phone`, `fax`, `website`, `street_address`, `mailing_address`, `toll_free_number`, `email`, `sponsored_mlos`, `fiscal_year_end`, `formed_in`, `date_formed`, `stock_symbol`, `business_structure`, `has_regulatory_actions`, `active_branch_count`, `inactive_branch_count`, `branches_url`).

#### Scenario: Populated company summary
- **WHEN** a company summary provides legal name, contact details, addresses, formation metadata, sponsored MLO count, and regulatory actions status
- **THEN** the returned `company` dictionary contains the normalized values with `date_formed` as an ISO date, `sponsored_mlos` as an integer, and `has_regulatory_actions` as a boolean

#### Scenario: Placeholder or blank summary values
- **WHEN** a company summary field is empty or contains a placeholder such as `None` or `Not Provided`
- **THEN** the parser sets that field to `None`

#### Scenario: Intentional omission of page title
- **WHEN** a company page is parsed
- **THEN** the returned `company` dictionary does not include a `page_title` field

### Requirement: Branch summary extraction
The parser SHALL extract active branch count, inactive branch count, and the branches listing URL into `company.active_branch_count`, `company.inactive_branch_count`, and `company.branches_url` when present on the company page.

#### Scenario: Branch summary counts and link present
- **WHEN** the page displays active and inactive branch counts and a link to the company branches page
- **THEN** `active_branch_count` and `inactive_branch_count` are parsed as integers (handling comma-formatted numbers) and `branches_url` contains the resolved absolute URL

#### Scenario: Branch summary absent
- **WHEN** the page does not include branch counts or a branches link
- **THEN** `active_branch_count`, `inactive_branch_count`, and `branches_url` are set to `None` without appending a warning

### Requirement: Structured company name records
The parser SHALL emit a `names` list aligned with `CompanyName` records containing `name` and `name_type` values restricted to `OTHER_TRADE`, `PRIOR_OTHER_TRADE`, and `PRIOR_LEGAL`.

#### Scenario: Current and prior company names present
- **WHEN** the summary includes comma-, semicolon-, or newline-delimited other trade names, prior other trade names, and prior legal names
- **THEN** `names` includes one deduplicated entry per `(name_type, name)` using the matching allowed `name_type`, and `company.trade_name` retains the full un-truncated trade-name summary text

#### Scenario: No alternate or prior company names
- **WHEN** other trade name, prior other trade name, and prior legal name fields are absent or placeholders
- **THEN** `names` is an empty list

### Requirement: Company state license and registration extraction
The parser SHALL extract both active and inactive company state license and registration rows into a `licenses` list aligned with `CompanyLicense` field names (`nmls_license_record_id`, `license_name`, `license_number`, `authorized_to_conduct_business`, `is_active`, `original_issue_date`, `license_status`, `status_date`, `renewed_through`).

#### Scenario: Active and inactive licenses with details
- **WHEN** a company page includes active and inactive license sections with detail row IDs (such as `licenseDetails_<id>`), license attributes, and authorization indicators
- **THEN** `licenses` contains one dictionary per license with `is_active` reflecting its section, integer `nmls_license_record_id` and `renewed_through`, ISO dates, boolean `authorized_to_conduct_business`, and normalized nullable strings

#### Scenario: Missing license sections
- **WHEN** a company page does not contain any state license or registration table
- **THEN** `licenses` is an empty list and the parser appends a diagnostic warning

#### Scenario: License row missing record ID or details
- **WHEN** a license row lacks a numeric NMLS license record ID or its expected details row
- **THEN** the parser preserves available summary fields with missing values set to `None` and appends a diagnostic warning

### Requirement: Nested regulator, resident agent, license trade names, and status history
Each extracted company license SHALL include nested `regulator` (`name`, `home_url`, `complaint_url`), `resident_agent` (`company_name`, `agent_name`, `title`, `address`, `phone`, `fax`, or `None`), `trade_names` (list of unique strings), and `status_history` (`start_date`, `end_date`, `end_status_label`, `authorized_to_conduct_business`).

#### Scenario: License with regulator links, resident agent, trade names, and history
- **WHEN** a license row and its details block provide regulator and complaint URLs, registered/resident agent contact fields, license-level trade names, and historical status rows
- **THEN** the parser populates `regulator`, `resident_agent`, `trade_names`, and `status_history` with normalized values, keeping open-ended end labels in `end_status_label` and `end_date` as `None`

#### Scenario: License without resident agent or trade names
- **WHEN** a license details block has no resident agent fields or lists no license-level trade names
- **THEN** `resident_agent` is `None` and `trade_names` is an empty list

### Requirement: Company regulatory action extraction
The parser SHALL extract company regulatory action rows into `regulatory_actions` aligned with `CompanyRegulatoryAction` field names (`regulator_name`, `regulator_url`, `action_type`, `action_date`, `multi_state_action_id`, `docket_number`, `document_title`, `document_url`).

#### Scenario: Regulatory action rows present
- **WHEN** the page contains a company regulatory actions section with regulator links, action types, dates, multi-state action IDs, docket numbers, and document links
- **THEN** `regulatory_actions` contains one normalized dictionary per row with ISO `action_date` and resolved URLs

#### Scenario: Regulatory actions indicated but unextractable
- **WHEN** the summary indicates regulatory actions exist (`has_regulatory_actions` is `True`) but no action rows can be extracted
- **THEN** `regulatory_actions` is empty and the parser appends a diagnostic warning noting that regulatory action details were not extracted

#### Scenario: No regulatory actions
- **WHEN** the summary reports no regulatory actions (`None`)
- **THEN** `has_regulatory_actions` is `False` and `regulatory_actions` is an empty list without adding an action warning

### Requirement: Non-fatal normalization and diagnostic warnings
The parser SHALL normalize dates, integers, booleans, whitespace, relative URLs, and empty tooltip elements while recording non-fatal issues in `warnings` instead of aborting extraction.

#### Scenario: Unrecognized date or integer format
- **WHEN** a date field does not match `MM/DD/YYYY` or a numeric field (such as branch count, sponsored MLO count, or renewed-through year) is not a valid integer
- **THEN** the parser sets that field to `None` and appends a diagnostic warning

#### Scenario: Relative and fragment links
- **WHEN** an extracted link is a relative path on NMLS Consumer Access
- **THEN** the parser resolves it against the NMLS Consumer Access origin, and ignores `#`-only fragment links by returning `None`

### Requirement: Direct extraction and in-memory output
The parser SHALL extract company details directly from the loaded HTML (including collapsed rows) and return the structured dictionary in memory without network or database I/O, while keeping existing `INDIVIDUAL` parsing behavior unchanged.

#### Scenario: Standalone company parsing execution
- **WHEN** the parser is invoked on a company entity HTML string containing collapsed license details
- **THEN** it returns the complete company dictionary in memory without clicking controls, writing to any database, or altering `INDIVIDUAL` parsing output
