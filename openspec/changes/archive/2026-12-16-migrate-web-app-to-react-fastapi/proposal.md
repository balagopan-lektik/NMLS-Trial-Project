# Proposal

## Why

The web application is currently a server-rendered Express/EJS app, while the desired stack is a React frontend built with Vite and a FastAPI backend. Migrating the web application to those frameworks will establish a separate frontend/API boundary without changing the existing product behavior, PostgreSQL data, or role-based protections.

## What Changes

- Replace server-rendered EJS pages with React screens and a FastAPI JSON API for authentication, entity browsing, and profile data.
- Preserve registration, login/logout, directory, profile, and role-specific field visibility behavior.
- Keep PostgreSQL-backed, HTTP-only cookie sessions and current-role authorization checks. Users will sign in again once after cutover.
- Configure credentialed CORS and CSRF protection for the separate localhost frontend and API ports.
- Keep the existing PostgreSQL data and schema; keep the standalone scraper outside this web migration.
- **BREAKING**: Browser workflows will use the React app and JSON API instead of relying on the existing Express routes returning HTML.

## Capabilities

### New Capabilities

- `user-authentication`: Authenticate users through the FastAPI service and maintain PostgreSQL-backed cookie sessions.
- `role-based-access`: Preserve trusted role assignment and enforce current database roles on protected API operations.
- `entity-browsing`: Provide role-appropriate individual and company directories through the API and React frontend.
- `entity-profile-details`: Present the existing role-appropriate entity profile fields and administrator-only details in React.

### Modified Capabilities

None. The repository has no main-spec capabilities yet; the new specs will capture the existing behavior that this migration must preserve.

## Impact

- Replace the Express entry point, route handlers, EJS views, and Node authentication tests with FastAPI services, React/Vite pages, and Python/frontend tests.
- Preserve the PostgreSQL tables, existing SQL migrations, entity records, and scraping utility.
- Update dependency manifests, local development instructions, test commands, and environment configuration for the two local services.
- Add API contracts and CORS/CSRF configuration for browser requests carrying session cookies.
