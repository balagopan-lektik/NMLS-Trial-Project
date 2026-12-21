# Proposal

## Why

On `CompanyProfilePage`, the **Regulatory Actions** section currently uses `<RecordsSection>`, displaying all regulatory action records expanded by default. Switching it to a collapsible dropdown (`<RecordsDisclosure>`) keeps the company profile compact while preserving the `#RegulatoryActions` anchor link and existing admin-only permissions.

## What Changes

- Add an optional `id` prop to `RecordsDisclosure` in `frontend/src/components/profile/RecordSections.jsx` (`<Card id={id}>`).
- Switch **Regulatory Actions** in `frontend/src/pages/CompanyProfilePage.jsx` from `<RecordsSection>` to `<RecordsDisclosure>` with `id="RegulatoryActions"`.
- Add test coverage in `frontend/test/pages.test.jsx` verifying **Regulatory Actions** on the Company page starts collapsed (`aria-expanded="false"`) and expands to show records when clicked.

## Capabilities

### New Capabilities
<!-- None (`skip_specs: true` in .openspec.yaml). -->

### Modified Capabilities
<!-- None. -->

## Impact

- **Source**: `frontend/src/components/profile/RecordSections.jsx`, `frontend/src/pages/CompanyProfilePage.jsx`.
- **Tests**: `frontend/test/pages.test.jsx`.
- **Permissions**: No changes to `isAdmin` gating or backend RBAC.
