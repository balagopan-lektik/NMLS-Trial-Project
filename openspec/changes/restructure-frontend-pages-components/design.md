# Design

## Context

See `proposal.md` for motivation. All route components, TanStack Query hooks, UI components, and formatting utilities currently reside in `frontend/src/pages.jsx`, imported by `frontend/src/App.jsx` and `frontend/test/pages.test.jsx`.

## Goals / Non-Goals

**Goals:**
- Separate `frontend/src/pages.jsx` cleanly into `utils/`, `hooks/`, `components/`, and `pages/` modules.
- Preserve all component names, props, CSS classes, routes, and TanStack Query/Axios behavior.
- Update `App.jsx` and `frontend/test/pages.test.jsx` imports and verify all existing checks pass.

**Non-Goals:**
- Changing UI layout, styling (`styles.css`), API client (`api.js`), or runtime behavior.
- Adding TypeScript or introducing new dependencies.

## Decisions

### 1. Target module layout
- **`frontend/src/utils/formatters.js`**: `hasValue`, `humanize`, `formatValue`, `formatCount`, `formatDate`, `getBranchUrl`.
- **`frontend/src/hooks/useAuth.js`**: `useCurrentUserQuery`, `useLogoutMutation`, `useProfileData`.
- **`frontend/src/components/PageShell.jsx`**: `PageShell`.
- **`frontend/src/components/profile/`**:
  - `ProfileFrame.jsx` (`ProfileFrame`)
  - `BasicInformation.jsx` (`BasicInformation`)
  - `DataFields.jsx` (`DataFields`, internal `FragmentField`)
  - `RecordSections.jsx` (`RecordDisclosure`, `RecordsSection`, `RecordsDisclosure`, `RecordList`)
  - `LicenseSection.jsx` (`LicenseSection`)
- **`frontend/src/pages/`**:
  - `LoginPage.jsx`
  - `RegisterPage.jsx`
  - `DirectoryPage.jsx`
  - `IndividualProfilePage.jsx`
  - `CompanyProfilePage.jsx`
  - `NotFoundPage.jsx`

### 2. Direct imports vs. barrel file
- **Decision**: Update `App.jsx` and `frontend/test/pages.test.jsx` to import directly from `src/pages/<PageName>.jsx`, and delete `frontend/src/pages.jsx` to avoid leaving a legacy re-export file.
- **Alternative considered**: Keeping `pages.jsx` as a barrel re-export. Rejected because direct imports make file ownership explicit and avoid unused barrel indirection.

### 3. Keep `LoginPage` and `RegisterPage` forms separate
- **Decision**: Extract `LoginPage.jsx` and `RegisterPage.jsx` as independent page components rather than prematurely abstracting a shared `AuthForm.jsx`, keeping each screen self-contained if registration fields diverge later.

## Risks / Trade-offs

- **Broken relative imports during split** → Extract bottom-up (`utils/` → `hooks/` → `components/` → `pages/` → `App.jsx` & `pages.test.jsx`), then verify with `npm run lint`, `npm test`, and `npm run build`.
