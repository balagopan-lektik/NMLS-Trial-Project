# Proposal

## Why

On `CompanyProfilePage`, the sections below **Regulatory Actions** (`Employment Relationships`, `License Trade Names`, and `License Status History`) either render all entries at once (`<RecordsSection>`) or start completely collapsed without a 3-entry preview (`<RecordsDisclosure>`). Giving all three sections a consistent 3-entry default with a `"View all (N more)"` dropdown matches **State Licenses and Registrations** and keeps the Company profile page concise.

## What Changes

- Add an optional `defaultVisible` prop to `RecordsSection` and `RecordsDisclosure`, and an optional `summaryFields` prop to `RecordList` (passed through by `RecordsSection` and `RecordsDisclosure`) in `frontend/src/components/profile/RecordSections.jsx` so records can display a 3-entry cap with `"View all (N more)"` and a per-record `"More details"` dropdown for non-summary fields.
- Update **Regulatory Actions** in `frontend/src/pages/CompanyProfilePage.jsx` to pass `defaultVisible={3}` and `summaryFields={["id", "company_id", "regulator_name"]}` on `<RecordsDisclosure>`.
- Update `Employment Relationships`, `License Trade Names`, and `License Status History` in `frontend/src/pages/CompanyProfilePage.jsx` to use `<RecordsSection defaultVisible={3} ... />`.
- Add test coverage in `frontend/test/pages.test.jsx` verifying both the **Regulatory Actions** summary/details + 3-entry limit and the 3-entry default + `"View all (N more)"` expansion for sections below **Regulatory Actions**.

## Capabilities

### New Capabilities
<!-- None (`skip_specs: true` in .openspec.yaml). -->

### Modified Capabilities
<!-- None. -->

## Impact

- **Source**: `frontend/src/components/profile/RecordSections.jsx`, `frontend/src/pages/CompanyProfilePage.jsx`.
- **Tests**: `frontend/test/pages.test.jsx`.
- **Permissions**: No changes to `isAdmin` gating or backend RBAC.
