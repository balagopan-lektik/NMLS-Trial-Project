# Design

## Context

See proposal.md for the motivation and the spec delta for observable behavior. Admin detail routes already load full entity rows, while non-admin routes explicitly select permitted fields. The templates already render a grouped Basic Information area and compose an individual's available name components for the admin heading.

## Goals / Non-Goals

**Goals:**
- Make the entity name available in Basic Information to every role already authorized to open that entity profile.
- Preserve explicit non-admin projections and the existing entity-category access rules.
- Omit the individual Name field when every name component is empty.

**Non-Goals:**
- Expose any other admin-only entity fields or related records to non-admin users.
- Change role allowlists, dashboard behavior, profile headings, or database schemas.

## Decisions

### Extend non-admin projections only with name fields

Add `first_name`, `middle_name`, and `last_name` to the individual non-admin projection, and `legal_name` to the company non-admin projection. Keep the existing selected fields and admin `SELECT *` behavior unchanged. This provides the required display data while preserving the explicit allowlist boundary; broadening non-admin queries to `SELECT *` was rejected because it would expose unrelated stored fields.

### Render names in Basic Information for all permitted roles

Use the existing individual name composition, trimming and joining the non-empty first, middle, and last components. Use the company's `legal_name` as its Name value. Add a labeled Name field to each Basic Information layout for admins and non-admins; retain the current heading behavior and other admin-only sections. Omit the individual field if all components are missing. EJS escaping remains in use for database values.

### Verify the access boundary with route tests

Update entity-browsing tests to assert that authorized non-admin users see the Name field for the entity category they can access, while restricted fields remain absent and individual/company category denials continue to hold. Keep admin coverage for both name values and test omitted names where no components are available.

## Risks / Trade-offs

- **Non-admin profile views now include an entity name** -> This is the explicitly requested visibility change; only name columns are added to the existing projections.
- **Name components may be null or blank** -> Compose from available components and omit the field when none remain.

## Migration Plan

No database migration is needed because the required name columns already exist. Rollback consists of reverting the route projections and Basic Information rendering; stored data is unchanged.
