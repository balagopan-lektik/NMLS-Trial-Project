# Proposal

## Why

The application registers and authenticates users using `username_`, `password_`, and `role`, but the checked-in SQL schema defines different columns and omits the role. A database created from the SQL file therefore cannot support the current application queries.

## What Changes

- Align the `users` table definition in `queries.sql` with the account fields used by registration and login.
- Keep this change limited to the schema contract; do not alter authentication behavior or application routes.
- Treat migration of an existing database or its data as out of scope until its current schema is inspected.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. This corrects the schema implementation to match existing application behavior and does not introduce a new user-facing requirement.

## Impact

- `queries.sql`: the declared `users` table schema.
- Existing local databases may need a migration if their schema differs from the aligned definition.
