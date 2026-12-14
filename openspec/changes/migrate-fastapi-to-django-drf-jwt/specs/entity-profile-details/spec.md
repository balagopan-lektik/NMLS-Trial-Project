# Spec Delta

## Purpose

Presents stored individual and company profile information to authorized users while preserving role-based field visibility and administrator-only related details.

## ADDED Requirements

### Requirement: Non-admin individual profiles show only permitted basic details
The system SHALL limit general and individual users to an individual's name, NMLS ID, phone, fax, other names, prior other names, prior legal names, and associated regulatory actions.

#### Scenario: General or individual user opens an individual profile
- **WHEN** an authorized general or individual user opens an individual profile
- **THEN** the profile displays only the defined basic fields and regulatory actions

#### Scenario: Individual has no name components
- **WHEN** an authorized user opens an individual profile whose name components are all missing
- **THEN** the profile omits the Name field

### Requirement: Non-admin company profiles show only permitted basic details
The system SHALL limit general and company users to a company's legal name, NMLS ID, street address, mailing address, phone, toll-free number, fax, website, and email.

#### Scenario: General or company user opens a company profile
- **WHEN** an authorized general or company user opens a company profile
- **THEN** the profile displays only the defined basic company fields

### Requirement: Administrators can view all stored profile information
The system SHALL allow administrators to view all stored entity fields and related records for individual and company profiles.

#### Scenario: Administrator opens an individual profile
- **WHEN** an administrator opens an individual profile
- **THEN** the profile includes all stored individual fields and available related records

#### Scenario: Administrator opens a company profile
- **WHEN** an administrator opens a company profile
- **THEN** the profile includes all stored company fields and available related records

### Requirement: Profiles identify the entity and omit unavailable values
The system SHALL display a labeled Name field using the composed individual name or company legal name, and SHALL omit fields with missing values.

#### Scenario: Authorized user views an individual profile
- **WHEN** an authorized user opens an individual profile with available name components
- **THEN** the Name field shows the available first, middle, and last name components in order, joined with spaces

#### Scenario: Authorized user views a company profile
- **WHEN** an authorized user opens a company profile with a legal name
- **THEN** the Name field shows the company's legal name

#### Scenario: Profile field is unavailable
- **WHEN** an authorized user opens a profile with a missing optional field
- **THEN** the profile omits that field rather than showing an empty value

### Requirement: Administrator profile expansions preserve existing detail behavior
The system SHALL keep administrator-only employment and license details expandable and SHALL show only the stored branch summary for companies.

#### Scenario: Administrator expands individual employment history
- **WHEN** an administrator opens the employment-history section for an individual with employment records
- **THEN** the profile displays the associated employment records

#### Scenario: Administrator views more than five licenses
- **WHEN** an administrator opens a profile with more than five licenses
- **THEN** the profile shows up to five prioritized licenses and an action to reveal the complete list

#### Scenario: Administrator views company branch information
- **WHEN** an administrator opens a company profile with stored branch counts or a branches link
- **THEN** the profile shows the available summary and link without presenting unavailable branch locations
