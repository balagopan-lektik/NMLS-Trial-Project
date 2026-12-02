# Design

## Context

See `proposal.md` for the motivation. The application reads and writes `username_`, `password_`, and `role`; `queries.sql` currently declares a different set of user columns.

## Goals / Non-Goals

**Goals:**
- Make the checked-in `users` table definition compatible with the registration and login queries.
- Keep the change limited to the declarative SQL schema.

**Non-Goals:**
- Changing application routes, authentication behavior, or role assignment.
- Migrating an existing database or changing existing data.

## Decisions

- Use `username_`, `password_`, and `role` as the column names because they match the current SQL in `index.js`.
- Preserve the existing primary key and username uniqueness/non-null constraints. Keep the existing password column size and nullability, and add `role` as a text column without introducing new validation constraints.
- Update the schema definition in `queries.sql` only. Do not add a migration script because the current state of any existing database has not been inspected.

## Risks / Trade-offs

- [An existing local database may still have the old column names] → This change updates the checked-in schema only; inspect the database and create a separate migration if needed.
- [The role column accepts values not recognized by the application] → Role validation and authorization are outside this schema-alignment change.
