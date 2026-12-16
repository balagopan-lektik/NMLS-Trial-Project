# Spec Delta

## Purpose

Provides centered, role-aware individual and company profile pages that display available database information and let administrators expand related history and licensing details.

## ADDED Requirements

### Requirement: Profile pages display available permitted details
The system SHALL present individual and company details in a centered profile layout, keep permitted basic details visible without requiring expansion, and omit fields whose database values are missing.

#### Scenario: Authorized user opens an individual or company profile
- **WHEN** an authorized user opens an entity profile
- **THEN** the profile displays its available permitted basic details without requiring the user to expand a section and omits missing values

### Requirement: Expanding profile sections preserves role-based visibility
The system SHALL apply the existing role-based field visibility to every profile section and SHALL NOT reveal restricted information when a section is expanded.

#### Scenario: Non-admin user opens a profile with expandable administrator details
- **WHEN** a non-admin user opens or interacts with an individual or company profile
- **THEN** the user sees only the fields and related information allowed by the existing role policy

### Requirement: Administrators can expand available individual employment history
The system SHALL keep individual employment history collapsed by default and allow an administrator to reveal existing employment relationship records when records are present.

#### Scenario: Administrator expands employment history
- **WHEN** an administrator selects the employment-history control on an individual profile
- **THEN** the profile displays the employment relationship records associated with that individual

#### Scenario: Individual has no employment history records
- **WHEN** an administrator opens an individual profile with no employment relationship records
- **THEN** the profile omits the employment-history section

### Requirement: License lists show five prioritized records before expansion
The system SHALL show up to five available license records, prioritizing active or current records and then the most recently dated records, and provide an action to reveal the complete list when more than five records exist.

#### Scenario: Administrator views a profile with more than five licenses
- **WHEN** an administrator opens an individual or company profile with more than five license records
- **THEN** the profile shows the first five prioritized records and an action to view all licenses

#### Scenario: Administrator requests all licenses
- **WHEN** an administrator selects the view-all action for a license list
- **THEN** the profile displays every license record for that entity

#### Scenario: Entity has no license records
- **WHEN** an administrator opens an individual or company profile with no license records
- **THEN** the profile omits the license section

### Requirement: Company profiles show only stored branch summary information
The system SHALL show available company branch counts and the stored branches link to administrators, without presenting unavailable per-location details.

#### Scenario: Company has branch summary but no individual branch records
- **WHEN** an administrator opens a company profile with branch counts or a branches link but no individual branch-location records
- **THEN** the profile displays the available counts and link and omits a detailed branch-location list
