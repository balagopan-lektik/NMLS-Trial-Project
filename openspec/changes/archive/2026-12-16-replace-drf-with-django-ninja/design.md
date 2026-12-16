# Design

## Context

See `proposal.md` for motivation and scope. The existing Django API uses DRF views, serializers, authentication and permission classes, plus drf-spectacular at `/api/schema`. The React client depends on existing API paths and JSON behavior. Django account storage, SimpleJWT tokens, the CSRF/origin middleware, and NMLS SQL query functions are independent of DRF and should remain the system of record.

## Goals / Non-Goals

**Goals:**
- Replace the DRF request/response and schema layers with Django Ninja while preserving the existing browser-facing contract.
- Make authentication and role policy explicit at each protected operation and keep database-backed account status and role checks current.
- Keep the change deployable without Django or NMLS database migrations.

**Non-Goals:**
- Change React code, API paths, user/account storage, token lifetimes, cookie policy, CSRF/CORS policy, role policy, or NMLS query behavior.
- Redesign endpoint payloads or introduce new API features.

## Decisions

### Mount a Django Ninja API at the existing API prefix

Create one `NinjaAPI` with routers for authentication and entity operations and include it beneath `/api/`. Keep `/health` and `/api/auth/csrf` as Django views if that best preserves their existing middleware behavior. Configure Ninja's schema endpoint at `/api/schema`, replacing drf-spectacular without moving the URL. Keep route paths and methods explicit, including the existing no-trailing-slash paths.

This keeps deployment and frontend routing stable. Moving endpoints or changing the prefix would require client changes and add migration risk without helping the framework replacement.

### Use Pydantic schemas and explicit response projections

Replace DRF serializers with Ninja request/response schemas. Define narrow response schemas for each role-visible projection; do not expose raw query results or Django model fields. Keep `api.nmls_queries` and its SQL projections unchanged. Preserve omission of unavailable values and the current distinction between admin detail and non-admin profile responses.

Ninja's default validation and exception responses can differ from DRF. Add explicit validation/exception mapping where needed so existing status codes and JSON error contracts remain stable, and declare response schemas/statuses for OpenAPI.

### Keep cookie JWT behavior, but replace DRF-bound refresh plumbing

Implement a Ninja cookie-authenticator that validates the access token with SimpleJWT, loads the current Django user, and rejects missing, inactive, deleted, malformed, or expired credentials consistently with current behavior. Use protected routers for authenticated operations and explicit role allowlists for each protected entity operation; missing or invalid policy must fail closed.

Keep the existing login, registration, logout, cookie helpers, and CSRF/origin middleware semantics. Replace the DRF-only `TokenRefreshSerializer` with SimpleJWT token classes and the existing rotation/blacklist settings. Preserve five-minute access tokens, one-day refresh tokens, refresh rotation, blacklisting, and the current cookie/body responses. Do not copy role claims into authorization decisions.

This avoids retaining DRF solely as a transitive implementation detail. The alternative of keeping DRF installed for the refresh serializer would leave framework coupling behind and undermine full removal.

### Replace framework-specific tests with contract tests

Move API tests from DRF request factories and `APIClient` to Django's test client and/or Django Ninja's test client. Keep integration tests for middleware-enforced CSRF/origin checks on Django's client. Assert the existing authentication, status/error, cookie, route, role, projection, and OpenAPI contracts; retain frontend tests as an independent compatibility check and do not edit frontend files.

### No database migration or data cutover

This changes only Python API plumbing and dependencies. Keep Django models, migrations, JWT blacklist tables, account records, NMLS tables, and query services unchanged. Roll back by redeploying the previous application version; do not reverse migrations or alter data.

## Risks / Trade-offs

- [Ninja's default validation, authentication, and exception handling may change observable responses] → Explicitly map errors and assert endpoint-by-endpoint status and JSON compatibility in API tests.
- [A route may be accidentally exposed or omit its role policy during the move] → Put protected operations behind the shared cookie authenticator, require explicit role allowlists, and test anonymous, disallowed-role, unknown-role, and changed-role cases.
- [A manual SimpleJWT refresh implementation may fail to rotate or blacklist tokens exactly as the serializer did] → Test rotation, replay rejection, expiration, malformed and missing cookies, logout revocation, and cookie attributes against the configured token lifetimes.
- [Generated OpenAPI output will differ after switching generators] → Preserve `/api/schema`, verify all current paths and response/error definitions are present, and treat generator-specific formatting as non-contractual.

## Migration Plan

1. Add Django Ninja and introduce the API/router, schema, auth, role-check, and compatibility error layers while the current DRF implementation remains available for focused verification.
2. Move authentication and entity endpoints to Ninja, preserving the existing data-access functions and middleware; port endpoint and security tests to Django/Ninja test clients.
3. Switch URL routing and schema generation to Ninja, remove DRF-specific settings, dependencies, imports, and test utilities, and update backend setup documentation.
4. Run backend tests against the dedicated test database, frontend tests/build, and the browser auth/entity smoke flow. Confirm the frontend source has no changes and `/api/schema` remains available.
5. Deploy the application version with no database migration. If validation fails, redeploy the previous version; no data restoration or reverse migration is required.

## Open Questions

None. The change is explicitly scoped to preserve the existing external contract.
