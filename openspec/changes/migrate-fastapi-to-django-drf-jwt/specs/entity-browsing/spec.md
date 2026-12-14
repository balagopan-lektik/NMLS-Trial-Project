# Spec Delta

## Purpose

Allows authenticated users to browse the stored NMLS individual and company records permitted by their account role.

## ADDED Requirements

### Requirement: Entity lists are determined by the user's role
The system SHALL show admins and general users both entity categories, individual users only individuals, and company users only companies. Individual and company roles SHALL not be limited to records associated with the account.

#### Scenario: Admin or general user opens the directory
- **WHEN** an authenticated admin or general user opens the entity directory
- **THEN** the system displays both individual and company lists

#### Scenario: Individual user opens the directory
- **WHEN** an authenticated individual user opens the entity directory
- **THEN** the system displays all individuals and no companies

#### Scenario: Company user opens the directory
- **WHEN** an authenticated company user opens the entity directory
- **THEN** the system displays all companies and no individuals

### Requirement: Entity lists include every matching record and identify each row
The system SHALL return the complete role-permitted lists without search or pagination, identifying individuals by primary name and NMLS ID and companies by legal name and NMLS ID.

#### Scenario: User views an entity list
- **WHEN** an authorized user opens an individual or company list
- **THEN** every matching record is present with its primary name and NMLS ID

#### Scenario: An entity has no display name
- **WHEN** an authorized user views an individual list row whose name components are all missing
- **THEN** the row identifies the record with an unnamed-individual fallback and its NMLS ID
