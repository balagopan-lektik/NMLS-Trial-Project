# Design

## Context

See `proposal.md` for the motivation. The Express application already loads the authenticated user's current database role in `requireRoles` and renders a minimal `/dashboard` page. PostgreSQL contains individual and company base tables, related detail tables, and the company extensions from migration 004. There is no user-to-entity relationship.

## Goals / Non-Goals

**Goals:**
- Use the existing authenticated role to determine which entity lists and details a request may access.
- Enforce field visibility before data reaches the rendered view.
- Reuse the current NMLS schema without adding a user-to-entity association.

**Non-Goals:**
- Adding account ownership or tenant scoping for individual or company records.
- Adding search, pagination, entity editing, or a role-management interface.
- Changing authentication, registration, session handling, or the database schema.

## Decisions

- Keep the dashboard as the authenticated entry point and render the entity categories permitted for `req.authenticatedUser.role`. Use separate individual and company detail routes with explicit role allowlists: admins and general users may open either type; individual users may open only individuals; company users may open only companies. Continue to rely on `requireRoles` to obtain the current trusted role from PostgreSQL on each protected request.
- Use fixed, role-specific server-side query projections. Non-admin individual detail data includes NMLS ID, phone, fax, other names, prior other names, prior legal names, and associated regulatory actions. Non-admin company detail data includes NMLS ID, street address, mailing address, phone, toll-free number, fax, website, and email. Do not fetch admin-only fields for these views or accept a client-supplied field list. Admin detail views retrieve all stored entity fields and related records.
- Use the existing primary-name and NMLS ID columns for list rows: individual name fields for individuals, and legal name for companies. Return every matching row in one response, as requested; do not add pagination or search.
- Treat individual and company roles as category-wide, not ownership-based. Do not add a relationship to `users` or filter entity queries by the account ID.
- Use parameterized queries for selected entity IDs and render only the role-specific result shape. Load related admin records without a broad join that would duplicate parent rows.
- No migration is needed. Roll back by removing the new routes and views; the existing account and NMLS tables remain unchanged.

## Risks / Trade-offs

- [Category-wide roles expose every matching record to each account with that role] -> Enforce route allowlists server-side, preserve operator-managed role assignment, and test that each role cannot open the other entity type.
- [Non-admin fields include individual contact information and regulatory actions, and company addresses/contact details] -> Treat the agreed basic-field lists as explicit access policy and ensure queries do not return additional columns to templates.
- [Loading every matching entity at once may become slow as the database grows] -> Avoid per-row database queries and keep the result sets limited to the requested list columns; revisit pagination if measured performance requires it.
- [Name information exists in both base and related name tables] -> Use the established primary-name fields for list labels and render the agreed basic name fields from their corresponding stored values without exposing other name categories unintentionally.

## Migration Plan

No schema migration is required. Deploy the protected routes and views with the existing schema. Rollback consists of reverting those application changes; no data migration or database rollback is needed.
