# Proposal

## Why

`frontend/src/pages.jsx` has grown to ~800 lines and mixes four distinct responsibilities in one file: route-level page screens, TanStack Query data/auth hooks, reusable UI components, and pure formatting helpers. Splitting it into dedicated `pages/`, `components/`, `hooks/`, and `utils/` directories makes the frontend easier to navigate, maintain, and extend.

## What Changes

- Extract pure formatting and URL helpers (`hasValue`, `humanize`, `formatValue`, `formatCount`, `formatDate`, `getBranchUrl`) into `frontend/src/utils/formatters.js`.
- Extract shared auth/profile hooks (`useCurrentUserQuery`, `useLogoutMutation`, `useProfileData`) into `frontend/src/hooks/useAuth.js`.
- Extract layout and profile UI components into `frontend/src/components/PageShell.jsx` and `frontend/src/components/profile/` (`ProfileFrame.jsx`, `BasicInformation.jsx`, `DataFields.jsx`, `RecordSections.jsx`, `LicenseSection.jsx`).
- Split the six route components into individual files under `frontend/src/pages/` (`LoginPage.jsx`, `RegisterPage.jsx`, `DirectoryPage.jsx`, `IndividualProfilePage.jsx`, `CompanyProfilePage.jsx`, `NotFoundPage.jsx`) and remove the monolithic `frontend/src/pages.jsx`.
- Update imports in `frontend/src/App.jsx` and `frontend/test/pages.test.jsx`.

## Capabilities

### New Capabilities
<!-- None: pure structural refactor with no new observable behavior (`skip_specs: true` in .openspec.yaml). -->

### Modified Capabilities
<!-- None: no requirement changes. -->

## Impact

- **Source**: `frontend/src/App.jsx`, new modules under `frontend/src/{pages,components,hooks,utils}/`, removal of `frontend/src/pages.jsx`.
- **Tests**: `frontend/test/pages.test.jsx` (updated imports).
- **Behavior / Backend**: No runtime behavior, routes, CSS classes, or backend API changes.
