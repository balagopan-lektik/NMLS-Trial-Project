# Spec Delta

## Purpose

Provides centered, role-aware individual and company profiles with the available entity information and administrator-only related details.

## ADDED Requirements

### Requirement: Authorized profiles display the entity name in Basic Information
The system SHALL display an individual's composed name or a company's legal name in a labeled Name field for every role already authorized to access that profile. This SHALL NOT expose other restricted fields or grant access to other entity types.

#### Scenario: An authorized non-admin views an individual
- **WHEN** a user with the `general` or `individual` role opens an individual profile they are authorized to view
- **THEN** Basic Information includes the available first, middle, and last name components in order, joined with spaces

#### Scenario: An authorized non-admin views a company
- **WHEN** a user with the `general` or `company` role opens a company profile they are authorized to view
- **THEN** Basic Information includes the company's legal name

#### Scenario: An administrator views either profile type
- **WHEN** an administrator opens an individual or company profile
- **THEN** Basic Information includes the individual's composed name or the company's legal name

#### Scenario: Individual name components are missing
- **WHEN** an authorized user opens an individual profile whose name components are all missing
- **THEN** the profile omits the Name field rather than displaying an empty or placeholder value

#### Scenario: A role requests a profile outside its permitted entity category
- **WHEN** a user with an `individual` or `company` role requests the other entity category's profile
- **THEN** the request remains denied and no entity name is disclosed
