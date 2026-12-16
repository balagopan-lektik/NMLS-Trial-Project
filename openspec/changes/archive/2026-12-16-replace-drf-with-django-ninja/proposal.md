# Proposal

## Why

The backend currently uses Django REST Framework, but the desired API framework is Django Ninja. Replacing the framework now keeps the Django backend while avoiding an unnecessary frontend migration by preserving the API contract the React client already consumes.

## What Changes

- Replace DRF views, serializers, authentication/permission integration, and schema generation with Django Ninja equivalents.
- Remove DRF and DRF-specific schema dependencies, settings, and test utilities; retain Django and SimpleJWT token behavior without DRF serializers.
- Preserve API paths, request and response shapes, status/error behavior, cookie JWT flows, CSRF/CORS protections, role checks, entity data visibility, and the `/api/schema` URL.
- Keep all frontend source and behavior unchanged.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. This is a framework replacement with no intended externally observable behavior changes; `skip_specs: true` is set for this reason.

## Impact

- Backend API routing, authentication, authorization, validation, OpenAPI generation, tests, dependency declarations, and backend setup documentation.
- Existing Django account storage, JWT cookies and token revocation, CSRF/CORS policy, NMLS queries and tables, and role-based response filtering remain in place.
- No frontend source changes; compatibility is verified against the existing frontend API tests and API contract.
