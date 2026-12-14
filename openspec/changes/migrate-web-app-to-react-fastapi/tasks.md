# Tasks

## 1. Project scaffolding

- [x] 1.1 Create the FastAPI backend package, configuration, PostgreSQL connection management, and health endpoint; verify the service starts with test settings and the health check succeeds.
- [x] 1.2 Create the Vite React frontend with routes for login, registration, directory, and profiles; reuse existing styles and verify the production build succeeds.

## 2. Backend authentication and authorization

- [x] 2.1 Add a non-destructive PostgreSQL migration for FastAPI sessions and implement opaque session cookies, expiry, rotation, CORS, and CSRF validation; verify persistence, rotation, expiry, and invalid-CSRF cases with backend tests.
- [x] 2.2 Implement registration, login, logout, current-user, and trusted admin-seed operations; verify generic login failures, server-assigned `general` roles, duplicate registration handling, and logout invalidation with PostgreSQL integration tests.
- [x] 2.3 Implement protected-operation dependencies that load the current database role and enforce explicit allowlists; verify denied, unknown, and revoked roles and document the backend configuration and seed procedure.

## 3. Entity API

- [x] 3.1 Implement role-filtered entity directory and individual/company profile endpoints using parameterized SQL; verify list membership, missing-record responses, and non-admin field projections against the dedicated test database.
- [x] 3.2 Add API contract tests for administrator related records, profile names, prioritized licenses, employment history, and company branch summaries; verify FastAPI's generated OpenAPI document describes the endpoints and response/error models.

## 4. React feature parity

- [x] 4.1 Implement the credentialed API client and session/CSRF handling; verify success, unauthenticated, authorization-denied, and validation-error states with frontend tests.
- [x] 4.2 Implement login and registration screens and the role-aware directory; verify registration/login flows and list visibility for each role with frontend tests.
- [x] 4.3 Implement individual/company profile screens, including admin-only expandable details; verify permitted fields, omitted missing values, and expansion behavior with frontend tests and a production build.

## 5. Cutover and verification

- [x] 5.1 Update setup documentation with backend/frontend installation, separate localhost ports, environment configuration, PostgreSQL migration, test commands, and one-time reauthentication; verify the documented clean-start steps.
- [x] 5.2 Switch the project entry points to FastAPI and Vite and remove obsolete Express/EJS runtime dependencies and tests while retaining migrations and the standalone scraper; verify no web startup or test path depends on the removed runtime.
- [x] 5.3 Run backend integration tests against the dedicated test database and frontend tests/build; verify the complete register, login, role-based directory, profile, and logout flows against the new services.
