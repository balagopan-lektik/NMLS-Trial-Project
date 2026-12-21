# Spec Delta

## Purpose

Defines the observable behavior of the frontend HTTP client and client-side data fetching, authentication state caching, and mutation lifecycle when communicating with the backend API.

## ADDED Requirements

### Requirement: Credentialed HTTP transport with CSRF protection
The frontend HTTP client SHALL send credentials with every API request and attach a valid CSRF token header to all state-changing requests (`POST`, `PUT`, `PATCH`, `DELETE`).

#### Scenario: Bootstrapping and reusing CSRF token on login and logout
- **WHEN** the user submits login credentials without a prior CSRF token and then logs out
- **THEN** the client fetches a CSRF token before login, sends the bootstrapped token on login, updates the stored token from the login response, and sends the updated token on logout

### Requirement: Single-flight session refresh on expired access
The frontend HTTP client SHALL automatically attempt a single session refresh and retry the failed request once when a protected endpoint responds with HTTP `401`.

#### Scenario: Protected request succeeds after refresh
- **WHEN** a protected API request returns HTTP `401` and the refresh endpoint succeeds
- **THEN** the client retries the original protected request once and returns its response

#### Scenario: Refresh failure surfaces without infinite retry
- **WHEN** a protected API request returns HTTP `401` and the refresh endpoint also fails
- **THEN** the client surfaces the refresh failure without retrying the protected request again

### Requirement: Structured API error normalization
The frontend HTTP client SHALL normalize non-2xx JSON and invalid non-JSON responses into structured errors preserving the HTTP status code and human-readable detail message.

#### Scenario: Validation error formatting
- **WHEN** the backend returns HTTP `422` with a list of field validation errors
- **THEN** the client rejects with an error whose status is `422` and whose message joins the field locations and messages

### Requirement: Dependent authenticated data loading
Protected pages SHALL verify the authenticated user before fetching directory or entity profile data and SHALL redirect unauthenticated users to `/login` without redundant retries.

#### Scenario: Unauthenticated visitor on protected page
- **WHEN** an unauthenticated user visits `/dashboard` or an entity profile route and the current-user check returns HTTP `401`
- **THEN** the page does not request directory or profile data, does not retry the `401` response, and redirects to `/login`

#### Scenario: Authenticated user loads directory or profile
- **WHEN** the current-user check succeeds for an authenticated user
- **THEN** the page fetches the directory or entity profile data and renders the role-permitted sections

### Requirement: Session cache lifecycle on login and logout
The frontend SHALL clear all cached user, directory, and entity profile data when the user logs out so no prior session data persists across accounts.

#### Scenario: Logging out clears cached session state
- **WHEN** an authenticated user clicks "Log out" and the logout request completes
- **THEN** all cached query data is cleared and the user is navigated to `/login`
