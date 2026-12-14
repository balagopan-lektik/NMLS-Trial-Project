# Spec Delta

## Purpose

Ensures protected API operations use trusted, current account roles and deny access unless an explicit authorization rule permits it.

## ADDED Requirements

### Requirement: Authorization uses the current stored role
The system SHALL load the authenticated account's current role from the database and check it against an explicit role allowlist before executing each protected operation.

#### Scenario: Role is explicitly allowed
- **WHEN** an authenticated account requests an operation that allows its current role
- **THEN** the system permits the operation to continue

#### Scenario: Role is not allowed
- **WHEN** an authenticated account requests an operation that does not allow its current role
- **THEN** the system denies the operation

#### Scenario: Role is revoked
- **WHEN** an account's role changes and the account makes another protected request
- **THEN** the authorization decision uses the updated stored role

### Requirement: Only recognized roles are authorized
The system SHALL recognize only `admin`, `general`, `individual`, and `company`; any other role value SHALL be denied.

#### Scenario: Account has an unrecognized role
- **WHEN** an authenticated account has a role outside the recognized set
- **THEN** the system denies access to protected operations

### Requirement: Unconfigured permissions are denied
The system SHALL deny protected operations that have no explicit role policy.

#### Scenario: Operation has no role policy
- **WHEN** an authenticated user requests an operation with no configured role allowlist
- **THEN** the system denies the operation

### Requirement: The initial administrator is created through a trusted process
The system SHALL provide a trusted bootstrap process for creating the initial administrator and SHALL NOT permit public registration to assign the administrator role.

#### Scenario: Operator bootstraps the initial administrator
- **WHEN** an authorized operator runs the documented bootstrap process
- **THEN** the system creates or promotes an account with the `admin` role without exposing credentials in source code

#### Scenario: Public registration requests administrator access
- **WHEN** a visitor submits registration data requesting the `admin` role
- **THEN** the system creates the account with the `general` role
