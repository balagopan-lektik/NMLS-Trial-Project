# Tasks

## 1. Company Records Dropdowns & Tests

- [x] 1.1 Add optional `summaryFields` support to `RecordList` and optional `defaultVisible` + `summaryFields` support to `RecordsSection` and `RecordsDisclosure` in `frontend/src/components/profile/RecordSections.jsx`.
- [x] 1.2 Update `CompanyProfilePage.jsx` so **Regulatory Actions** uses `<RecordsDisclosure id="RegulatoryActions" defaultVisible={3} summaryFields={["id", "company_id", "regulator_name"]} ... />` and `Employment Relationships`, `License Trade Names`, and `License Status History` use `<RecordsSection defaultVisible={3} ... />`; add test coverage in `frontend/test/pages.test.jsx` and verify `npx vitest run test/pages.test.jsx` passes.

## 2. Frontend Verification

- [x] 2.1 Run `npm run lint`, `npm test`, and `npm run build` in `frontend/` and verify all checks pass with zero errors.
