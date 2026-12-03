# Spec Delta

## Purpose

Allows registered users to verify their identity and maintain a secure login session across requests to protected application pages.

## ADDED Requirements

### Requirement: Users can sign in with credentials
The system SHALL verify a submitted username and password against the stored account and password hash before establishing an authenticated session.

#### Scenario: Valid credentials
- **WHEN** a user submits valid credentials
- **THEN** the system establishes an authenticated session for that account

#### Scenario: Invalid credentials
- **WHEN** a user submits an unknown username or an incorrect password
- **THEN** the system displays the same generic login failure message without revealing which credential was incorrect

### Requirement: Authenticated sessions have a bounded lifecycle
The system SHALL rotate the session identifier after successful login and invalidate the authenticated session on logout or expiry.

#### Scenario: Session identifier rotation
- **WHEN** a user successfully logs in
- **THEN** the authenticated session uses a new session identifier

#### Scenario: Logout
- **WHEN** an authenticated user logs out
- **THEN** the session is invalidated and cannot authorize later requests

#### Scenario: Expired session
- **WHEN** a session has expired and the user requests a protected page
- **THEN** the request is treated as unauthenticated

### Requirement: Protected pages require authentication
The system SHALL prevent unauthenticated requests from accessing protected pages.

#### Scenario: Unauthenticated page request
- **WHEN** a visitor requests a protected page without a valid session
- **THEN** the system redirects the visitor to the login page
