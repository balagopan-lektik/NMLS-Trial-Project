# Proposal

## Why

When per-entry detail dropdowns and `"View all ..."` dropdowns are expanded, `<CollapsibleTrigger>` currently sits above `<CollapsibleContent>`, leaving a vacant gap between the summary content and the expanded content while keeping the chevron arrow in the middle of the card. Moving `<CollapsibleContent>` before `<CollapsibleTrigger>` and removing the hardcoded `mt-3` gap makes expanded information flow seamlessly right below the summary and pushes the arrow down to the bottom.

## What Changes

- Remove the hardcoded `mt-3` from `CollapsibleContent` in `frontend/src/components/ui/collapsible.jsx` so callers control spacing explicitly.
- Update `PaginatedRecordList` and `RecordList` in `frontend/src/components/profile/RecordSections.jsx` so `<CollapsibleContent>` renders before `<CollapsibleTrigger>` with seamless spacing (`mt-2`/`mb-2` on per-entry fields, `mb-3` on `"View all"` lists).
- Update `LicenseSection` in `frontend/src/components/profile/LicenseSection.jsx` so `<CollapsibleContent>` renders before `<CollapsibleTrigger>` for `"View all licenses (N more)"`.
- Add `mt-3` explicitly where `<CollapsibleTrigger>` remains above `<CollapsibleContent>` (section-level headers: `RecordDisclosure`, `RecordsDisclosure`, and Branch Summary in `CompanyProfilePage.jsx`).

## Capabilities

### New Capabilities
<!-- None (`skip_specs: true` in .openspec.yaml). -->

### Modified Capabilities
<!-- None. -->

## Impact

- **Source**: `frontend/src/components/ui/collapsible.jsx`, `frontend/src/components/profile/RecordSections.jsx`, `frontend/src/components/profile/LicenseSection.jsx`, `frontend/src/pages/CompanyProfilePage.jsx`.
- **Tests**: Existing `frontend/test/pages.test.jsx` assertions continue to pass without functional changes.
