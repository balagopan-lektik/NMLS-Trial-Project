# Tasks

## 1. LicenseSection Threshold & Tests

- [x] 1.1 Update `frontend/src/components/profile/LicenseSection.jsx` to show 3 licenses by default (`DEFAULT_VISIBLE_LICENSES = 3`) and put the rest inside the `"View all licenses (N more)"` collapsible dropdown.
- [x] 1.2 Update `frontend/test/pages.test.jsx` to assert `"View all licenses (3 more)"` for the 6-license Individual profile and add a Company profile test case verifying the 3-entry default and dropdown expansion; verify `npx vitest run test/pages.test.jsx` passes.

## 2. Frontend Verification

- [x] 2.1 Run `npm run lint`, `npm test`, and `npm run build` in `frontend/` and verify all checks pass with zero errors.
