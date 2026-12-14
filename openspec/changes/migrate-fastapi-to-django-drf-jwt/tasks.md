# Tasks

## 1. Django project foundation

- [ ] 1.1 Add Django, Django REST Framework, Simple JWT, PostgreSQL, CORS, and test dependencies; create the Django project and verify it starts with isolated test settings.
- [ ] 1.2 Define the custom Django user model and role choices before the initial migration; verify migrations create only Django-owned tables and leave the existing NMLS schema untouched.
- [ ] 1.3 Add unmanaged mappings or scoped query services for the existing NMLS tables and implement a health endpoint; verify database readiness and run Django migration checks.
- [ ] 1.4 Document backend installation, environment configuration, migrations, and local startup commands; verify the documented steps work against a dedicated test database.

## 2. Authentication and account replacement

- [ ] 2.1 Implement public registration with server-assigned `general` role and Django password hashing; verify role-forgery, duplicate-account, and password-hash tests.
- [ ] 2.2 Implement login and refresh endpoints that issue HttpOnly access/refresh cookies, rotate refresh tokens, and blacklist used tokens; verify valid, invalid, expired, and replayed-token cases.
- [ ] 2.3 Implement CSRF and configured-origin checks for cookie-authenticated state-changing requests, plus secure cookie settings; verify missing/invalid CSRF and disallowed-origin cases.
- [ ] 2.4 Implement logout to revoke the refresh token and clear cookies, and add a trusted initial-administrator management command; verify refresh rejection after logout and secure admin bootstrap.
- [ ] 2.5 Add authentication integration tests and update backend setup/admin documentation, including the no-account-migration cutover; verify all documented auth flows and error responses.

## 3. Authorization and entity API

- [ ] 3.1 Implement DRF authentication that loads the current active account and role for each protected request, plus explicit default-deny role permissions; verify role change, inactive account, unknown role, and unconfigured-permission cases.
- [ ] 3.2 Implement role-filtered entity directories and individual/company profiles using explicit projections and serializers; verify list membership, field allowlists, missing records, administrator details, and existing response shapes for every role.
- [ ] 3.3 Add DRF API tests for profile related records, licenses, employment history, regulatory actions, company branch summaries, and error contracts; verify the API schema exposes the intended routes and responses.

## 4. React API integration

- [ ] 4.1 Update the API client to send credentialed requests, obtain/send CSRF proof, and handle login, refresh, and logout cookie flows without exposing JWTs to JavaScript; verify token cookies are never read or stored by the client.
- [ ] 4.2 Preserve login, registration, directory, and profile screen behavior against the Django API; verify existing frontend tests and add focused refresh/error-state coverage.
- [ ] 4.3 Document the frontend/backend origins and browser authentication setup; verify a browser smoke test succeeds with exact configured CORS origins.

## 5. Cutover and end-to-end verification

- [ ] 5.1 Update cutover and rollback instructions, including database backup, new-account registration, administrator bootstrap, legacy auth-table retention, and cleanup timing; verify every documented operation is safe for NMLS data.
- [ ] 5.2 Remove FastAPI runtime dependencies, startup paths, and obsolete session tests only after Django coverage passes; verify no runtime or test command depends on FastAPI.
- [ ] 5.3 Run backend tests, frontend tests/build, and the complete register/login/refresh/role-check/directory/profile/logout flow against a dedicated test database; verify NMLS records remain unchanged and existing accounts are not migrated.
