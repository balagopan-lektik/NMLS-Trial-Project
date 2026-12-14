# Proposal

## Why

The profile Basic Information layout currently omits the entity name for non-admin users, even though those users are authorized to view the corresponding profile. Showing the individual or company name there will make the profile identifiable without broadening access to other restricted fields.

## What Changes

- Display an individual's composed name and a company's legal name as a `Name` field in Basic Information for every role already authorized to view that profile.
- Extend non-admin detail queries only with the name fields needed for that display; keep existing entity-category restrictions and all other role-based field visibility unchanged.
- Add role-aware tests for name visibility and preservation of restricted-field boundaries, and update the profile documentation.

## Capabilities

### New Capabilities

- `entity-profile-details`: Role-aware individual and company profile behavior, including the entity name in Basic Information for all authorized viewers.

### Modified Capabilities

None. The repository has no durable specs under `openspec/specs`; this reuses the profile capability path from the completed profile change.

## Impact

- Individual and company detail-route projections in `app.js`.
- The Basic Information sections in the individual and company EJS templates.
- Entity-browsing tests and the profile behavior documentation.
- No schema, migration, or dependency changes.
