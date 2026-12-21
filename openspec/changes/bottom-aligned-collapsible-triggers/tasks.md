# Tasks

## 1. Bottom-Aligned Collapsible Triggers

- [x] 1.1 Remove the hardcoded `mt-3` from `CollapsibleContent` in `frontend/src/components/ui/collapsible.jsx` and add `mt-3` explicitly to top-triggered section disclosures (`RecordDisclosure`, `RecordsDisclosure` in `RecordSections.jsx`, and Branch Summary in `CompanyProfilePage.jsx`).
- [x] 1.2 Reorder `<CollapsibleContent>` before `<CollapsibleTrigger>` with seamless spacing in `RecordList`, `PaginatedRecordList` (`frontend/src/components/profile/RecordSections.jsx`), and `LicenseSection` (`frontend/src/components/profile/LicenseSection.jsx`) so expanded content pushes the arrow down without any vacant gap; verify `npx vitest run test/pages.test.jsx` passes.

## 2. Frontend Verification

- [x] 2.1 Run `npm run lint`, `npm test`, and `npm run build` in `frontend/` and verify all checks pass with zero errors.
