# Tasks

## 1. Session infrastructure

- [x] 1.1 Add `express-session` and `connect-pg-simple`, use a shared PostgreSQL pool configured from environment variables, and configure the persistent session store and secure cookie settings; verify sessions persist across requests in a dedicated test database.
- [x] 1.2 Add an `.env.example` and project setup documentation for database/session configuration and test database setup; verify the documented steps work from a clean database.

## 2. Authentication lifecycle

- [x] 2.1 Update login to verify bcrypt hashes, return a generic failure for unknown users or wrong passwords, regenerate the session on success, and add HTTP tests for successful and failed login.
- [x] 2.2 Add logout and an authenticated dashboard route; verify logout invalidates the session and requests without a valid session redirect to login.

## 3. Trusted role assignment and authorization

- [x] 3.1 Update the account schema and registration flow so new accounts always receive `general`, constrain stored roles to the four recognized values, and remove role selection from public registration; add tests proving submitted role values cannot elevate an account.
- [x] 3.2 Add a manual initial-admin seed procedure that stores a bcrypt hash, document operator-managed role updates, and verify an admin can be seeded without placing a plaintext password in source or SQL.
- [x] 3.3 Add server-side role middleware that loads the current role from PostgreSQL, requires explicit role allowlists, and denies unknown or unconfigured permissions; test allowed, denied, revoked, and unknown-role cases.

## 4. Integrated verification

- [x] 4.1 Run the complete HTTP integration suite against the dedicated test database and verify the full register, login, protected-route, role-check, and logout flow.
