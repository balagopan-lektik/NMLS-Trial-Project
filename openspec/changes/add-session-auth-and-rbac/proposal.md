# Proposal

## Why

The application verifies passwords but does not establish a persistent authenticated session or protect routes with server-side authorization. Role-based data access is planned, so the app needs a secure authentication and authorization foundation before protected data routes are added.

## What Changes

- Add login, logout, and persistent server-side sessions for authenticated users.
- Require authentication for protected routes and enforce role checks on the server.
- Configure database and session secrets outside source code and document initial setup.
- Prevent public registration from selecting a role; assign the `general` role by default and assign elevated roles through a trusted process.
- Bootstrap the initial administrator through a manual database seed after the database is created.
- Deny access by default when a role or route permission is not explicitly configured.
- Defer row- and field-level data visibility rules until the business data model and access policy are defined.

## Capabilities

### New Capabilities

- `user-authentication`: Authenticate account credentials and maintain server-side login sessions.
- `role-based-access`: Assign trusted roles and enforce server-side authorization checks.

### Modified Capabilities

None.

## Impact

- `index.js` and the login/registration views.
- The PostgreSQL user/session schema, initial administrator seed, and required session-store dependencies.
- Project setup documentation for database initialization and administrator seeding.
- Authentication and authorization tests.
- No business-data tables or role-specific row/field visibility policies are introduced in this change.
