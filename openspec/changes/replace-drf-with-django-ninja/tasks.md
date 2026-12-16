# Tasks

## 1. Ninja API foundation

- [ ] 1.1 Add a Django Ninja dependency compatible with the project's Django version and verify it installs in the documented backend environment.
- [ ] 1.2 Create and mount the Ninja API under `/api/`, retain `/health` and `/api/auth/csrf`, and expose its schema at `/api/schema`; verify the URL resolves and the generated schema is valid.

## 2. Authentication and request protection

- [ ] 2.1 Port registration, login, current-user, and logout endpoints to Ninja schemas and routes; verify existing status codes, JSON bodies, and cookie attributes with focused API tests.
- [ ] 2.2 Replace the DRF refresh serializer with SimpleJWT token-class handling that preserves rotation and blacklisting; verify successful refresh, replay rejection, expiration, malformed/missing cookies, and logout revocation.
- [ ] 2.3 Port cookie JWT authentication to Ninja and protect authenticated routes using the current database user; verify inactive/deleted users and missing or invalid tokens are rejected, and role changes take effect immediately.
- [ ] 2.4 Verify CSRF token and allowed-origin checks still protect every state-changing API request using Django's CSRF-enforcing test client.

## 3. Entity API and role filtering

- [ ] 3.1 Port directory and individual/company profile routes to Ninja request/response schemas while retaining the existing NMLS query functions; verify role-based list membership, field allowlists, optional-value omission, and error contracts.
- [ ] 3.2 Enforce explicit role allowlists on every protected entity route; verify anonymous, disallowed, unknown-role, and unconfigured-policy requests are denied before entity queries run.
- [ ] 3.3 Verify the Ninja OpenAPI schema at `/api/schema` documents the current routes, cookie authentication, success responses, and error statuses.

## 4. Remove DRF and update backend documentation

- [ ] 4.1 Remove DRF and drf-spectacular dependencies, settings, imports, and test utilities after all routes use Ninja; verify no runtime or test module imports DRF and the backend dependency install succeeds.
- [ ] 4.2 Update backend setup and API-schema documentation for Django Ninja without changing frontend instructions; verify documented install and run commands remain accurate.

## 5. Integration verification

- [ ] 5.1 Run backend tests against the dedicated disposable PostgreSQL test database and verify authentication, role filtering, and NMLS data behavior remain intact.
- [ ] 5.2 Run frontend tests and build without modifying frontend source; verify the unchanged client completes the register/login/refresh/current-user/directory/profile/logout flow against the Ninja API.
- [ ] 5.3 Verify `/api/schema`, `/health`, and browser credentialed CORS behavior in the documented local setup, and confirm the migration requires no Django or NMLS database migration.
