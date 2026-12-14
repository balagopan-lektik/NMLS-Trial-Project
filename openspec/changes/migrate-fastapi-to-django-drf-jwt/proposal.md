# Proposal

## Why

The application currently uses FastAPI and opaque PostgreSQL-backed browser sessions, while the desired backend is Django REST Framework with JWT authentication. Replacing the backend will align the application with the requested Django stack while retaining the React experience and NMLS data access behavior.

## What Changes

- Replace the FastAPI service with a Django REST Framework API for authentication, authorization, entity directories, and profiles.
- Replace account storage and authentication with Django-compatible account management; existing account records and credentials will not be migrated, so users must register again.
- Authenticate browser requests with access and refresh JWTs in HttpOnly cookies. Protect cookie-authenticated state-changing requests with CSRF and origin validation.
- Load the current account and role for protected requests so account status or role changes take effect immediately.
- Preserve the existing React screens, API behavior and response shapes, PostgreSQL NMLS/entity records, and role-based field visibility.
- Provide a trusted initial-administrator bootstrap process and keep public registration from selecting a role.
- **BREAKING**: Existing accounts and FastAPI sessions will not carry over; users must create accounts again after cutover.

## Capabilities

### New Capabilities

- `user-authentication`: Register and authenticate Django accounts using cookie-delivered JWTs and secure refresh behavior.
- `role-based-access`: Enforce current trusted roles on protected API operations.
- `entity-browsing`: Preserve role-appropriate entity directory behavior through the DRF API.
- `entity-profile-details`: Preserve role-filtered profile fields and administrator-only related details.

### Modified Capabilities

None. The repository has no main-spec capabilities yet; the new specs will define the behavior for the Django-backed application.

## Impact

- Replace `backend/lektik_api` and its FastAPI dependencies, tests, and run configuration with a Django project and DRF application.
- Update the frontend API client only as needed for JWT cookie issuance, refresh, CSRF, and compatible API responses.
- Replace the FastAPI session migration and account-storage setup with Django account and JWT configuration, preserving existing NMLS/entity tables and data.
- Update setup, test, administrator bootstrap, and cutover documentation.
