# Spec Delta

## Purpose

Exposes stored individual license metadata, license status history, and office location records through the admin-only individual profile API and UI without altering non-admin access rules.

## ADDED Requirements

### Requirement: Extended individual license fields in admin API response
The individual profile API SHALL return `issue_date`, `authorized_to_conduct_business`, `status_date`, `renewed_through`, `regulator_url`, and `complaint_url` on each license entry for administrators, omitting null values.

#### Scenario: Admin retrieves individual profile with extended license metadata
- **WHEN** an administrator requests an individual profile whose license records contain the extended metadata fields
- **THEN** the response includes those non-null fields on the corresponding license entries in `related.licenses`

#### Scenario: Null extended license metadata omitted
- **WHEN** an administrator requests an individual profile where some extended license fields are null
- **THEN** those null fields are omitted from the serialized license entry

### Requirement: Individual license status history in admin API response
The individual profile API SHALL return `related.license_status_history` for administrators containing each history row annotated with its parent license context (`regulator_name`, `license_type`, and `license_number`).

#### Scenario: Admin retrieves individual license status history
- **WHEN** an administrator requests an individual profile with stored license status history entries
- **THEN** `related.license_status_history` includes those entries with dates, status labels, authorization flag, temporary authority begin date, and parent license identifiers ordered deterministically

### Requirement: Individual office locations in admin API response
The individual profile API SHALL return `related.office_locations` for administrators containing stored office location fields (`company_name`, `company_nmls_id`, `street_address`, `city_state_zip`, and `phone`).

#### Scenario: Admin retrieves individual office locations
- **WHEN** an administrator requests an individual profile with stored office location records
- **THEN** `related.office_locations` returns those records with null values omitted

### Requirement: Non-admin role restrictions preserved
The individual profile API SHALL continue omitting all related license metadata, status history, and office locations for non-admin roles.

#### Scenario: Non-admin requests individual profile
- **WHEN** a `general` or `individual` user requests an individual profile that has stored extended licenses, status history, and office locations
- **THEN** the API returns an empty `related` object and exposes none of those admin-only sections

### Requirement: Admin UI sections for individual status history and office locations
The individual profile page SHALL display `Office Locations` and `License Status History` sections to administrators when non-empty, hiding them when empty or when viewed by non-admin users.

#### Scenario: Admin views populated individual profile
- **WHEN** an administrator opens an individual profile containing office locations, license status history, and extended license fields
- **THEN** the page displays `Office Locations` and `License Status History` sections (showing up to 3 items initially with expand controls) and reveals the extended license fields inside each license card's expandable details

#### Scenario: Empty sections or non-admin view
- **WHEN** an individual profile has no office locations or status history, or is viewed by a non-admin user
- **THEN** those sections are not rendered
