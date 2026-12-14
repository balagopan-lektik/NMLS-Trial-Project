# Design

## Context

See `proposal.md` for motivation. The current React/Vite client calls a FastAPI JSON API on a separate local origin. FastAPI uses opaque PostgreSQL sessions and explicit role-specific SQL projections; the existing PostgreSQL database also contains the NMLS entity schema and records. The API exposes authentication, directory, and profile routes used by the current frontend.

## Goals / Non-Goals

**Goals:**
- Keep the React screens and existing API paths and response shapes stable where possible.
- Make Django REST Framework the API boundary and Django the owner of the replacement account store.
- Preserve NMLS/entity records and the existing role-specific data visibility behavior.
- Keep authorization decisions current by loading the account and role for each protected request.

**Non-Goals:**
- Migrate existing account records, credentials, or FastAPI sessions.
- Change the NMLS schema, scraper, entity policies, or directory/profile product behavior.
- Add search, pagination, entity CRUD, or account role-management screens.

## Decisions

### Django REST Framework replaces the FastAPI service

Create a Django project and DRF application in `backend/`; keep the Vite/React application in `frontend/`. Retain the current `/api/auth/*`, `/api/entities`, `/api/individuals/{id}`, and `/api/companies/{id}` contracts so the migration remains focused on the backend and authentication boundary. Use explicit serializers and preserve existing status/error shapes where they are consumed by the client.

The alternative—changing frontend routes and response contracts at the same time—would combine a UI/API redesign with a backend migration and make behavior regressions harder to isolate.

### Django owns a new account model; NMLS tables remain existing data

Define the custom Django user model before the first Django migration, with unique username, Django-managed password hashes, and the four supported roles. Use it as `AUTH_USER_MODEL`; create the new account table through Django migrations. Do not copy records or password hashes from the former `users` table. Existing users register again, public registration always assigns `general`, and a trusted management command bootstraps the first administrator.

Represent existing NMLS tables with unmanaged Django models (`managed = False`) or explicitly scoped query services so Django migrations cannot recreate or alter scraper-owned tables. Use explicit query projections and serializers for non-admin data; do not serialize unrestricted model rows into API responses. Keep the former account/session tables outside Django's active auth path and remove them only after the cutover/rollback window and a verified backup.

This avoids destructive changes to the populated NMLS schema. Migrating the former `users` table into Django's account schema was considered but rejected because the requested account-data replacement explicitly excludes existing accounts.

### Access and refresh JWTs use HttpOnly cookies

Use Django REST Framework Simple JWT for token validation, refresh-token rotation, and refresh-token blacklisting. Add API views that set access and refresh tokens as HttpOnly cookies instead of returning them to JavaScript. Keep the access token short-lived and the refresh token longer-lived and rotated; exact lifetimes can be configured before deployment.

Cookie authentication requires CSRF protection on state-changing requests. Require Django CSRF validation and an allowed `Origin`; configure exact frontend origins with credentialed CORS and never use a wildcard origin. Use `Secure` cookies over HTTPS and a same-site policy compatible with the deployment origins. The frontend keeps only the non-secret CSRF token and continues sending credentialed requests.

Bearer tokens stored in localStorage were rejected because JavaScript can read them. A bearer access token held in memory with a refresh cookie would reduce CSRF exposure on ordinary API calls, but the selected design uses cookies for both tokens and therefore applies CSRF checks consistently.

### Current database account state determines authorization

The DRF authentication path validates the access JWT, loads the referenced Django user from the database, and supplies that current user to permission checks. Permission classes use explicit role allowlists and deny inactive accounts, unknown roles, and operations without a policy. Do not trust a role embedded in a JWT as the authorization source; it could remain stale until token expiry.

The alternative of authorizing solely from JWT role claims is more stateless but would delay role changes and account disablement. A current-user lookup is an acceptable cost because these endpoints already query PostgreSQL for entity data.

### Preserve entity response filtering with explicit query and serializer boundaries

Keep the existing role-to-directory rules and per-profile field allowlists. Use role-aware DRF permissions plus explicit serializers/query projections, and keep administrator-only related data behind server-side checks. Reuse unmanaged models for the existing entity schema where practical; retain focused SQL for complex joins or ordering when ORM expressions would obscure existing query behavior.

The React UI may hide unavailable sections, but API responses remain the security boundary. Existing frontend tests and new DRF API tests must verify returned fields and records for every role.

### Cut over without migrating account/session state

Back up the database, deploy Django against the existing PostgreSQL database, and apply only Django-owned account/token migrations. Leave NMLS tables untouched. Existing accounts and FastAPI sessions are not carried forward; the new administrator bootstrap and user registration path must work before switching traffic. Keep the prior runtime and legacy auth tables only for a bounded rollback window, then remove obsolete FastAPI dependencies, tests, and auth tables after successful verification.

Rollback restores the prior backend and its legacy tables; accounts created in the new Django store are not automatically synchronized back.

## Risks / Trade-offs

- [A cookie configuration or CSRF/CORS mismatch can block browser requests] → Use exact configured origins, enforce CSRF on state-changing requests, and test the real Vite-to-Django browser flow.
- [A role-specific projection mistake can expose restricted fields] → Use explicit serializers/query projections and API tests that assert both allowed and forbidden fields for every role.
- [Users must create accounts again, and the old administrator is not migrated] → Document the break, test the trusted administrator bootstrap, and require it before cutover.
- [A copied access JWT can remain usable until it expires even after the browser clears its cookie] → Keep access-token lifetime short, rotate and blacklist refresh tokens, and have the API load current user status on each request.
- [Django migrations could damage scraper-owned tables if models are treated as managed] → Mark legacy NMLS models unmanaged and inspect migration plans before applying them.
- [Rollback cannot recover accounts created only in Django] → Keep a database backup and explicitly communicate that new accounts are not synchronized to the former backend.

## Migration Plan

1. Add Django/DRF dependencies, environment configuration, project scaffolding, and tests without changing the existing frontend or NMLS schema.
2. Create and migrate the new Django account model; add JWT cookie, refresh rotation/blacklisting, CSRF, CORS, and trusted administrator bootstrap behavior.
3. Implement API routes, current-role permission checks, NMLS data access, and role-specific serializers; verify API contracts against existing test scenarios.
4. Update the React API client for cookie-issued JWTs, refresh, and CSRF while retaining the current screens and API response handling.
5. Run backend and frontend tests, verify a clean setup against a dedicated test database, back up production data, and exercise registration, login, refresh, role changes, entity access, and logout before cutover.
6. Switch the frontend/API deployment to Django. Retain the old backend and legacy auth tables only during the rollback window; remove the obsolete FastAPI runtime and legacy auth tables after cutover verification and backup.

## Open Questions

- The exact access- and refresh-token lifetimes and production cookie/CORS origins depend on deployment requirements; set and verify them before production rollout.
