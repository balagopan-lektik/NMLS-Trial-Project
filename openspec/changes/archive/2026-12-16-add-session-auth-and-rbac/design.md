# Design

## Context

See `proposal.md` for the motivation. The app is an Express 4 and EJS site using PostgreSQL and bcrypt. It currently verifies credentials but has no session middleware, protected routes, or business-data tables. Registration currently accepts a role from the request.

## Goals / Non-Goals

**Goals:**
- Establish persistent authenticated sessions and route-level role checks.
- Assign new accounts `general` server-side and provide a trusted initial-admin seed.
- Deny access when a route has no explicit role policy.

**Non-Goals:**
- Defining which business records or fields each role can view; the data model does not exist yet.
- Building an in-app role-management interface; role changes remain operator-managed in PostgreSQL.
- Adding business-data routes or CRUD behavior.

## Decisions

- Use `express-session` with `connect-pg-simple` for server-side sessions. A PostgreSQL store fits this single-server-rendered app and supports invalidation; JWT adds token lifecycle and revocation complexity without a current API or separate client requirement. Use a shared `pg.Pool` for queries and session storage, not the current single `pg.Client`. Read database credentials and the session secret from environment configuration rather than source code.
- Keep only the account ID in the session. Regenerate the session identifier after successful bcrypt verification, load the current role from PostgreSQL for protected requests, and destroy the session on logout. This makes operator role changes effective on the next request.
- Use an eight-hour session lifetime, an `HttpOnly` and `SameSite=Lax` cookie, `Secure` cookies in production, and an environment-provided session secret. Do not use Express's in-memory session store.
- Assign `general` during public registration on the server, ignoring any submitted role. Restrict stored roles to `admin`, `general`, `individual`, and `company`. Create the first admin through a manual seed after database creation; the seed must store a bcrypt hash, not a plaintext password. Further role changes are direct operator-managed database updates for this scope.
- Put authentication middleware before protected routes and require an explicit role allowlist for each protected operation. Until business data and access rules are defined, do not expose business-data routes; any unconfigured operation is denied.
- Use Node's built-in `node:test` with HTTP-level tests for login, logout, session expiry, role assignment, role revocation, and default-deny behavior. Use a dedicated test database for PostgreSQL session and account integration tests.

## Risks / Trade-offs

- [Operator-managed role changes require database access] → Keep role changes out of public registration and document the trusted seed/update process; a management UI can be designed later.
- [Business-data permissions are not defined] → Deny all unconfigured data operations until a separate access-policy change specifies row and field visibility.
- [A manual admin seed can be misconfigured] → Require a bcrypt hash and never store the initial plaintext password in SQL or source control.
- [A PostgreSQL outage prevents session reads and writes] → Fail protected requests closed rather than treating a missing session as authenticated.

## Migration Plan

Create the initial account and session-store schema before starting the app, then run the administrator seed once. If a database is created before implementation, inspect its contents and prepare a migration rather than replacing existing data. Rollback must preserve the account table and avoid exposing protected routes without authorization.
