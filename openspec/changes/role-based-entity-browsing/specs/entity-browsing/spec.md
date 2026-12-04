# Spec Delta

## Purpose

Allows authenticated users to browse NMLS individual and company records according to their account role, with role-appropriate entity lists and detail fields.

## ADDED Requirements

### Requirement: Entity lists are determined by the user's role
The system SHALL show admins and general users both individual and company records, individual users all individual records, and company users all company records. Individual and company roles SHALL not be restricted to a record associated with the account.

#### Scenario: Admin or general user opens the entity directory
- **WHEN** an authenticated admin or general user opens the entity directory
- **THEN** the system displays both individual and company entity lists

#### Scenario: Individual user opens the entity directory
- **WHEN** an authenticated individual user opens the entity directory
- **THEN** the system displays all individual records and no company records

#### Scenario: Company user opens the entity directory
- **WHEN** an authenticated company user opens the entity directory
- **THEN** the system displays all company records and no individual records

### Requirement: Entity list rows identify records and include all matching records
The system SHALL identify individual list rows by primary individual name and NMLS ID, and company rows by legal name and NMLS ID. It SHALL return the complete matching list without search or pagination.

#### Scenario: User views an entity list
- **WHEN** an authorized user views an individual or company list
- **THEN** every matching record is present, and each row shows the entity's primary name and NMLS ID

### Requirement: Non-admin individual details show only the defined basic fields
The system SHALL limit individual detail views for general and individual users to NMLS ID, phone, fax, other names, prior other names, prior legal names, and associated regulatory actions.

#### Scenario: General or individual user selects an individual
- **WHEN** a general or individual user opens an individual record
- **THEN** the detail view shows only the defined basic individual fields and associated regulatory actions

### Requirement: Non-admin company details show only the defined basic fields
The system SHALL limit company detail views for general and company users to NMLS ID, street address, mailing address, phone, toll-free number, fax, website, and email.

#### Scenario: General or company user selects a company
- **WHEN** a general or company user opens a company record
- **THEN** the detail view shows only the defined basic company fields

### Requirement: Admin details include all stored entity information
The system SHALL allow admins to view all stored fields and related records for selected individual and company entities.

#### Scenario: Admin selects an individual or company
- **WHEN** an admin opens an individual or company record
- **THEN** the detail view includes all stored entity fields and associated records
