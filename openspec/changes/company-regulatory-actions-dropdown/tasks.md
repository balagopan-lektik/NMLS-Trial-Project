# Tasks

## 1. Company Regulatory Actions Dropdown & Tests

- [x] 1.1 Update `RecordsDisclosure` in `frontend/src/components/profile/RecordSections.jsx` to accept an optional `id` prop and pass it to `<Card id={id}>`.
- [x] 1.2 Switch **Regulatory Actions** in `frontend/src/pages/CompanyProfilePage.jsx` from `<RecordsSection>` to `<RecordsDisclosure id="RegulatoryActions" ... />` and add test coverage in `frontend/test/pages.test.jsx` verifying collapsed-by-default (`aria-expanded="false"`) and expansion on click; verify `npx vitest run test/pages.test.jsx` passes.

## 2. Frontend Verification

- [x] 2.1 Run `npm run lint`, `npm test`, and `npm run build` in `frontend/` and verify all checks pass with zero errors.
