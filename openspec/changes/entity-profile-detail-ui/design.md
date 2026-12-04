# Design

## Context

See proposal.md for the motivation and the spec delta for observable behavior. Detail routes are Express/EJS and already project non-admin data down to the allowed fields. Individual employment and license rows are loaded only for admins. The configured database has company branch counts and a `branches_url`, but no individual branch-location rows.

## Goals / Non-Goals

**Goals:**
- Keep the new disclosure controls accessible and usable without adding a front-end framework.
- Preserve the existing role checks at the route and data-query boundaries.
- Display only information already present in the database, omitting missing values and empty related sections.

**Non-Goals:**
- Change role permissions or the basic-field definitions.
- Reclassify existing employment relationships as self-reported data.
- Scrape branch pages or add database tables/migrations for unavailable branch locations.

## Decisions

### Centered profile layout and disclosures

Use the existing EJS templates and stylesheet, with a centered, width-constrained profile container. Use native `<details>` and `<summary>` disclosures for employment, the remainder of each license list, and company branches. This provides keyboard-accessible expand/collapse behavior without a JavaScript dependency; a custom disclosure widget was considered but is not needed for this interaction.

Keep the first five prioritized license records visible and place the remainder behind a “View all” disclosure. Order active/current records first, then use the most recent available license date, with a stable identifier as the final tie-breaker. The exact date columns differ between individual and company licenses and must use fields that exist in their respective schemas.

Render a field only when its database value is present, and omit related sections when they have no records. For company branch information, show stored active/inactive counts and the branches URL when present; do not render a detailed branch-location list because no per-location records exist in the configured database.

### Preserve role checks when rendering expanded data

Continue loading employment and license detail data only for admins, as the routes currently do. Render those disclosures and the company branch summary only where the existing role policy allows that data. Expansion changes presentation only; it does not change authorization or SQL field projections.

## Risks / Trade-offs

- **Database fields contain null or empty values** -> Omit those fields and sections instead of showing misleading placeholders.
- **Large related lists increase page payload** -> Keep non-admin queries restricted and render expanded records only for roles already authorized to receive them.
