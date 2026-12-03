# Spec Delta

## Purpose

Allows the application to make server-side authorization decisions from trusted account roles and denies access unless an explicit rule grants it.

## ADDED Requirements

### Requirement: Public registration cannot select an elevated role
The system SHALL assign new registrations the `general` role on the server and SHALL NOT accept a role selected by the registering user.

#### Scenario: Registration includes a forged role
- **WHEN** a user submits registration data containing `admin`, `individual`, or `company` as a role
- **THEN** the new account is assigned the `general` role

#### Scenario: Initial administrator is provisioned
- **WHEN** the database is initialized and the trusted administrator seed is applied
- **THEN** the initial account is assigned the `admin` role without exposing an administrator role option in public registration

### Requirement: Authorization checks use the current trusted role
The system SHALL check the authenticated account's current stored role against an explicit role allowlist before executing a protected operation.

#### Scenario: Role is explicitly allowed
- **WHEN** an authenticated account requests an operation that allows its current role
- **THEN** the system permits the operation to continue

#### Scenario: Role is not allowed or is unknown
- **WHEN** an authenticated account requests an operation and its current role is not in that operation's allowlist
- **THEN** the system denies the operation

#### Scenario: Role has been revoked
- **WHEN** an account's role is changed or revoked and the account makes another protected request
- **THEN** the authorization decision uses the updated stored role

### Requirement: Only recognized roles are valid
The system SHALL recognize only the `admin`, `general`, `individual`, and `company` roles; all other role values SHALL be denied.

#### Scenario: Account has an unrecognized role
- **WHEN** an authenticated account has a role value outside the recognized set
- **THEN** the system denies access to protected operations

### Requirement: Unconfigured permissions are denied
The system SHALL deny protected operations when no explicit role permission is configured for them.

#### Scenario: Business-data permission is not yet defined
- **WHEN** a user requests a business-data operation whose role policy has not been defined
- **THEN** the system denies the operation
