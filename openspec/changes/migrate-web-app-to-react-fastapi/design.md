# Design

## Context

See `proposal.md` for motivation. The current web app is Express/EJS with PostgreSQL queries in `app.js`, and its HTTP integration tests use a dedicated PostgreSQL database. Authentication uses `express-session` and `connect-pg-simple`; authorization reloads the account role from PostgreSQL. `scraping.py` is a separate utility and is not part of this migration.

The frontend and API will run on separate localhost ports during development. Production hostnames and deployment topology are not yet specified.

## Goals / Non-Goals

**Goals:**
- Keep the existing PostgreSQL account and NMLS data intact while replacing the web runtime.
- Make role and field filtering server-enforced at every API boundary.
- Support a React development server and a separately running FastAPI service with cookie credentials.
- Keep the standalone scraper runnable without requiring the web backend.

**Non-Goals:**
- Add entity search, pagination, CRUD, or account role-management features.
- Redesign the product UI or change the NMLS schema.
- Integrate scraper operations into the web API.

## Decisions

### Separate frontend and backend projects

Place the Vite application under `frontend/` and the FastAPI service under `backend/`. Keep database migrations at the repository root and keep `scraping.py` independent. This makes the two runtimes and their dependencies explicit; keeping a single mixed root manifest would obscure which files belong to each runtime.

### JSON REST API boundary

Use JSON endpoints for the React client:

- `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/logout`, and `GET /api/auth/me`.
- `GET /api/entities` returns only the entity lists permitted for the current role.
- `GET /api/individuals/{id}` and `GET /api/companies/{id}` return role-filtered profile data.

Use structured success and error responses rather than redirects or server-rendered HTML. React owns page navigation; FastAPI remains the authority for authentication, role checks, record selection, and field filtering. This keeps the browser UI separate without moving authorization into client code.

### Keep PostgreSQL and use parameterized SQL

Keep the existing account and NMLS tables and current query semantics. Use Psycopg with parameterized SQL rather than introducing an ORM: the current service already relies on explicit projections and joins, and preserving those projections reduces the risk of returning fields outside a role's policy. Add a separate FastAPI session table through a SQL migration; leave the legacy Express session table available during the rollback window.

### PostgreSQL-backed opaque sessions

Issue an opaque, unpredictable session identifier in an `HttpOnly` cookie and persist its account ID, expiry, and CSRF state in PostgreSQL. Rotate the identifier after credential verification, use an eight-hour lifetime, mark cookies `Secure` under HTTPS, and use `SameSite=Lax`. Re-read the user's role from PostgreSQL on each protected operation. Expire existing Express sessions at cutover rather than trying to interpret Express's cookie signature and serialized session format in FastAPI.

### Credentialed local origins with CSRF checks

Allow only explicitly configured frontend origins in FastAPI CORS settings, with credentials enabled; never use a wildcard origin for credentialed requests. The Vite client sends fetch requests with credentials included. Require a session-bound CSRF token on state-changing browser requests and validate the request origin. Production origins remain deployment configuration, not hard-coded values.

### React client with feature-parity screens

Use React routes for login, registration, the directory, and entity profiles. Reuse the current styles and existing profile information hierarchy where practical; do not make a visual redesign part of the migration. Keep the current role-specific screen visibility, but treat the API as the security boundary even when a client hides a section.

### Replace runtime-specific tests while keeping behavior coverage

Use pytest and FastAPI's test client for API and PostgreSQL integration cases, retaining coverage for session persistence, invalid credentials, role revocation, list membership, field visibility, and profile details. Add focused frontend tests for request states and role-aware rendering. Keep tests pointed at a dedicated test database, not the application database.

### Cut over without attempting session compatibility

Run the new service against the existing application database and a separate session table. Deploy the API and frontend together, expire the old Express cookie, and require users to sign in again. Keep the prior Node entry point and its session table through the rollback window; rollback restores the old app, while sessions created by the new service are discarded.

## Risks / Trade-offs

- [A role-filtering mistake could expose restricted entity fields] → Preserve explicit SQL projections and test every role against API response fields, not only rendered UI.
- [Cross-origin cookie requests may fail because of mismatched CORS or cookie settings] → Use a fixed development origin, credentialed requests, explicit origin configuration, and browser-level smoke tests.
- [Cookie authentication introduces CSRF risk] → Require a session-bound token and origin validation on state-changing requests.
- [Users lose their current login at cutover] → Make the one-time reauthentication explicit and retain the old deployment/session table for rollback.
- [A partial migration could leave two competing application runtimes] → Keep the cutover task explicit and remove Node web dependencies only after API, frontend, and integration tests pass.

## Migration Plan

1. Add the FastAPI backend, frontend project, dependency manifests, session-table migration, and test configuration without changing the existing application database tables.
2. Implement and test authentication, authorization, entity-list, and profile API behavior against the existing PostgreSQL schema.
3. Implement React screens and verify the feature-parity flows against the API on separate localhost ports.
4. Update setup and operator documentation, then run backend integration and frontend tests.
5. Cut over to the new services, expire Express cookies, and retain the old `user_sessions` table and deployment artifacts during the rollback window.
6. If rollback is needed, restore the previous Node application; if the new deployment is stable, remove obsolete Express/EJS runtime files and dependencies in this change's cleanup step.

## Open Questions

- The production frontend/API origins and hosting platform are unknown. Supply the exact allowed origins and HTTPS termination details before production deployment; local development does not depend on that choice.
