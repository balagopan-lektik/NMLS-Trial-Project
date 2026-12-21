# Proposal

## Why

`LicenseSection` currently shows 5 license entries before collapsing the remainder behind the `"View all licenses (N more)"` dropdown. On companies with 4 or 5 licenses, no dropdown appears, making the Company profile page feel inconsistent with Individual profiles that have 6+ licenses. Lowering the default visible limit to 3 keeps both Individual and Company profile pages compact and consistent.

## What Changes

- Update `frontend/src/components/profile/LicenseSection.jsx` to show 3 license entries by default (`licenses.slice(0, 3)`) and place any remaining entries (`licenses.slice(3)`) inside the `<Collapsible>` dropdown.
- Update `frontend/test/pages.test.jsx` to reflect the 3-entry default limit on Individual profiles and add coverage for the license dropdown on Company profiles.

## Capabilities

### New Capabilities
<!-- None (`skip_specs: true` in .openspec.yaml). -->

### Modified Capabilities
<!-- None. -->

## Impact

- **Source**: `frontend/src/components/profile/LicenseSection.jsx` (shared by `IndividualProfilePage` and `CompanyProfilePage`).
- **Tests**: `frontend/test/pages.test.jsx`.
