# Proposal

## Why

The current individual and company detail pages expose raw record fields without a centered profile layout or controls for long related lists. A role-aware profile presentation will keep important information immediately visible while letting admins expand longer histories and license or branch lists when needed.

## What Changes

- Add centered individual and company detail layouts with basic details visible by default.
- Add an expandable individual employment-history section using the existing employment relationship records.
- Show the first five individual and company licenses, prioritizing active/current records and then the most recent available dates, with a control to reveal the rest.
- Show available company branch counts and the branches link from the existing database; omit individual branch locations because they are not stored.
- Omit missing fields and empty related sections rather than displaying placeholders.
- Preserve existing role-based field visibility; expanding a section does not grant access to data a role cannot currently view.

## Capabilities

### New Capabilities

- `entity-profile-details`: Centered individual and company profile pages with role-aware expandable histories and license lists.

### Modified Capabilities

None. The repository has no durable specs to modify; this capability defines the new profile behavior.

## Impact

- Detail page templates and shared profile styling.
- Individual and company detail queries and role-aware rendering.
- Existing PostgreSQL data only; no scraping or database migration.
- Tests covering role visibility, missing data, default list limits, and expansion behavior.
