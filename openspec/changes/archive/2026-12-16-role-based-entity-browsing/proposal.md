# Proposal

## Why

Authenticated users currently see only their role, even though the database contains individual and company records. Add a role-aware browsing experience so users can browse the entity categories and fields permitted by their role.

## What Changes

- Add individual and company entity lists after login, with list rows showing the primary individual name or company legal name and NMLS ID.
- Let admins and general users browse both entity types; let individual users browse all individual records and company users browse all company records.
- Show admins all stored entity details and related records. Show non-admins the defined basic fields for the entity type.
- Return the complete matching list without search or pagination.
- Do not associate individual or company accounts with a particular entity; access is category-wide.

## Capabilities

### New Capabilities

- `entity-browsing`: Role-dependent listing and detail views for NMLS individuals and companies.

### Modified Capabilities

None.

## Impact

- `app.js` routes and role-aware PostgreSQL queries.
- EJS views for entity lists and entity details.
- Existing `individuals`, `companies`, and related NMLS tables, including the company details added by migration 004.
- Existing role authorization middleware; no authentication or account-to-entity schema changes are proposed.
