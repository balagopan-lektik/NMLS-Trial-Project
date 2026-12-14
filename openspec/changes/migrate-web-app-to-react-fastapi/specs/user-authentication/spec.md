# Spec Delta

## Purpose

Provides secure credential sign-in and bounded browser sessions for the React web application and its API.

## ADDED Requirements

### Requirement: Public registration creates a general account
The system SHALL create new accounts with the `general` role and SHALL NOT allow public registration to select an account role.

#### Scenario: Registration includes a forged role
- **WHEN** a visitor submits valid registration data with an `admin`, `individual`, or `company` role
- **THEN** the account is created with the `general` role

#### Scenario: Registration uses an existing username
- **WHEN** a visitor registers with a username already in use
- **THEN** the system rejects the registration without changing the existing account

### Requirement: Credential sign-in establishes a new authenticated session
The system SHALL verify the submitted username and password against the stored password hash before establishing a session, and SHALL rotate the session identifier after successful sign-in.

#### Scenario: Valid credentials
- **WHEN** a visitor submits valid credentials
- **THEN** the API establishes an authenticated session with a newly issued session identifier

#### Scenario: Invalid credentials
- **WHEN** a visitor submits an unknown username or an incorrect password
- **THEN** the API returns the same generic authentication failure without revealing which credential was incorrect

### Requirement: Browser sessions are persistent and bounded
The system SHALL store authenticated sessions server-side in PostgreSQL and SHALL invalidate them on logout or expiry.

#### Scenario: Session persists across requests
- **WHEN** an authenticated browser sends its session cookie on a later request before expiry
- **THEN** the API recognizes the same authenticated account

#### Scenario: Logout invalidates the session
- **WHEN** an authenticated user logs out
- **THEN** the server-side session is invalidated and cannot authorize later requests

#### Scenario: Expired session
- **WHEN** a browser presents an expired session cookie to a protected API operation
- **THEN** the API treats the request as unauthenticated

### Requirement: Cookie-authenticated mutations require CSRF protection
The system SHALL reject state-changing browser requests authenticated by a session cookie when they do not include valid CSRF protection.

#### Scenario: Mutation omits CSRF proof
- **WHEN** a browser submits a state-changing request with a valid session cookie but without valid CSRF proof
- **THEN** the API rejects the request without applying the mutation

### Requirement: Protected API operations require an authenticated session
The system SHALL reject requests to protected API operations when the browser has no valid authenticated session.

#### Scenario: Unauthenticated API request
- **WHEN** a visitor requests a protected API operation without a valid session
- **THEN** the API returns an unauthenticated response and does not expose protected data
