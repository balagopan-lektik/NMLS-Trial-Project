# Tasks

## 1. Extract Utilities & Hooks

- [x] 1.1 Create `frontend/src/utils/formatters.js` with `hasValue`, `humanize`, `formatValue`, `formatCount`, `formatDate`, and `getBranchUrl` and verify all 6 functions are exported.
- [x] 1.2 Create `frontend/src/hooks/useAuth.js` with `useCurrentUserQuery`, `useLogoutMutation`, and `useProfileData` and verify imports from `../api.js` resolve cleanly.

## 2. Extract Shared UI Components

- [x] 2.1 Create `frontend/src/components/PageShell.jsx` and verify `PageShell` renders the app header and main shell.
- [x] 2.2 Create `frontend/src/components/profile/` modules (`ProfileFrame.jsx`, `BasicInformation.jsx`, `DataFields.jsx`, `RecordSections.jsx`, `LicenseSection.jsx`) and verify all profile components export cleanly.

## 3. Split Pages & Update Imports

- [x] 3.1 Create `frontend/src/pages/` modules (`LoginPage.jsx`, `RegisterPage.jsx`, `DirectoryPage.jsx`, `IndividualProfilePage.jsx`, `CompanyProfilePage.jsx`, `NotFoundPage.jsx`) using the extracted hooks, components, and formatters.
- [x] 3.2 Update `frontend/src/App.jsx` and `frontend/test/pages.test.jsx` to import from `src/pages/*`, delete `frontend/src/pages.jsx`, and verify `npx vitest run test/pages.test.jsx` passes.

## 4. End-to-End Frontend Verification

- [x] 4.1 Run `npm run lint`, `npm test`, and `npm run build` in `frontend/` and verify all checks pass with zero errors.
