# Spec Delta

## Purpose

Allows users to register and authenticate with the Django-backed API using browser-safe JWT cookies while preserving bounded sessions and protecting cookie-authenticated requests.

## ADDED Requirements

### Requirement: Public registration creates a general account
The system SHALL create new accounts with the `general` role and SHALL NOT allow public registration to select an account role.

#### Scenario: Registration includes a forged role
- **WHEN** a visitor submits valid registration data with an `admin`, `individual`, or `company` role
- **THEN** the account is created with the `general` role

#### Scenario: Registration uses an existing username
- **WHEN** a visitor registers with a username already in use
- **THEN** the system rejects the registration without changing the existing account

### Requirement: Credential sign-in issues browser JWT cookies
The system SHALL verify account credentials before issuing an access JWT and a refresh JWT in HttpOnly cookies.

#### Scenario: Valid credentials
- **WHEN** a visitor submits valid credentials
- **THEN** the API issues an authenticated access JWT and refresh JWT as HttpOnly cookies

#### Scenario: Invalid credentials
- **WHEN** a visitor submits an unknown username or an incorrect password
- **THEN** the API returns the same generic authentication failure and issues no authenticated JWT

### Requirement: Refresh tokens are rotated and revocable
The system SHALL rotate refresh JWTs when they are used and SHALL reject refresh JWTs that have been revoked or expired.

#### Scenario: Refresh succeeds
- **WHEN** a browser submits a valid refresh cookie
- **THEN** the API issues a new access JWT and refresh JWT and invalidates the previously used refresh JWT

#### Scenario: Refresh token is invalid
- **WHEN** a browser submits an expired, revoked, or malformed refresh JWT
- **THEN** the API rejects the refresh request and does not issue authenticated cookies

### Requirement: Cookie-authenticated state changes require CSRF protection
The system SHALL reject state-changing browser requests authenticated by JWT cookies unless they include valid CSRF protection and an allowed request origin.

#### Scenario: Mutation omits CSRF proof
- **WHEN** a browser submits a state-changing request with an access JWT cookie but without valid CSRF proof
- **THEN** the API rejects the request without applying the mutation

#### Scenario: Mutation has an unapproved origin
- **WHEN** a browser submits a state-changing request from an origin not configured for the application
- **THEN** the API rejects the request without applying the mutation

### Requirement: Logout invalidates the refresh token
The system SHALL revoke the current refresh JWT and clear the authentication cookies when an authenticated user logs out.

#### Scenario: User logs out
- **WHEN** an authenticated user logs out
- **THEN** the refresh JWT cannot be used again and the browser authentication cookies are cleared

### Requirement: Existing account records are not carried into the new account store
The system SHALL use the new Django account store without migrating existing account records or credentials; existing users must register again after cutover.

#### Scenario: Existing account attempts to sign in after cutover
- **WHEN** a user submits credentials that exist only in the former account store
- **THEN** the API does not authenticate that user

#### Scenario: User registers after cutover
- **WHEN** a former user submits valid registration data after cutover
- **THEN** the API creates a new account with the `general` role
