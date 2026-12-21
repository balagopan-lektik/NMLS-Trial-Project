# Proposal

## Why

Each license entry in **State Licenses and Registrations** currently displays all stored fields at once (up to 19+ fields on Company licenses), making individual license cards noisy and hard to scan. Showing only `id`, `regulator_name`, `license_type` (or `license_name` on companies), and `license_status` by default—with all remaining fields tucked into a chevron-only entry dropdown—keeps license cards concise and consistent with **Regulatory Actions**.

## What Changes

- Update `CollapsibleTrigger` in `frontend/src/components/ui/collapsible.jsx` so triggers without visible text omit the empty label span and right-align the chevron icon cleanly.
- Update `RecordList` in `frontend/src/components/profile/RecordSections.jsx` so per-entry detail dropdowns render only the right-aligned chevron (`aria-label="More details"`) with no visible `"More details"` text.
- Update `frontend/src/components/profile/LicenseSection.jsx` to pass `summaryFields={["id", "regulator_name", "license_type", "license_name", "license_status"]}` to `RecordList` so both Individual and Company licenses share the same chevron-only entry dropdown.
- Update `frontend/test/pages.test.jsx` to verify that license summary fields are visible by default while extra fields (such as `license_number`) remain hidden until the chevron button (`aria-label="More details"`) is expanded.

## Capabilities

### New Capabilities
<!-- None (`skip_specs: true` in .openspec.yaml). -->

### Modified Capabilities
<!-- None. -->

## Impact

- **Source**: `frontend/src/components/profile/LicenseSection.jsx` (shared by `IndividualProfilePage` and `CompanyProfilePage`).
- **Tests**: `frontend/test/pages.test.jsx`.
- **Permissions**: No changes to `isAdmin` gating or backend RBAC.
