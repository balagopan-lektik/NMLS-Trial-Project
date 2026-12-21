# Tasks

## 1. License Card Summary & Details Dropdown

- [x] 1.1 Update `CollapsibleTrigger` in `frontend/src/components/ui/collapsible.jsx` and `RecordList` in `frontend/src/components/profile/RecordSections.jsx` so per-entry detail dropdowns render only the right-aligned chevron (`aria-label="More details"`) with no visible `"More details"` text.
- [x] 1.2 Update `frontend/src/components/profile/LicenseSection.jsx` to pass `summaryFields={["id", "regulator_name", "license_type", "license_name", "license_status"]}` to `RecordList` and update `frontend/test/pages.test.jsx` to verify summary fields by default and `"More details"` chevron expansion on Individual and Company licenses; verify `npx vitest run test/pages.test.jsx` passes.

## 2. Frontend Verification

- [x] 2.1 Run `npm run lint`, `npm test`, and `npm run build` in `frontend/` and verify all checks pass with zero errors.
