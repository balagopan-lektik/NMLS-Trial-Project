# Tasks

## 1. Dependencies & QueryClient Setup

- [x] 1.1 Install `axios` and `@tanstack/react-query` in `frontend/package.json` and verify `npm ls axios @tanstack/react-query` succeeds in `frontend/`.
- [x] 1.2 Configure `QueryClient` (with `retry` skipping `4xx` `ApiError`s) and wrap `<App />` in `<QueryClientProvider>` in `frontend/src/main.jsx`; verify `npm run build` succeeds.

## 2. Axios HTTP Client Migration

- [x] 2.1 Refactor `createApiClient` in `frontend/src/api.js` to use an Axios instance (`withCredentials: true`, optional `adapter` for tests) with request/response interceptors for `X-CSRF-Token` injection, single-flight `401` refresh + retry once, `204`/JSON validation, and `ApiError` normalization.
- [x] 2.2 Update `frontend/test/api.test.js` to exercise the Axios-based `createApiClient` via custom `adapter` and verify `npx vitest run test/api.test.js` passes all cases (CSRF lifecycle, 401/403 preservation, refresh + retry once, refresh failure, cookie non-exposure, 422 validation formatting).

## 3. TanStack Query Pages Migration

- [x] 3.1 Migrate `LoginPage` and `RegisterPage` in `frontend/src/pages.jsx` from manual `useState` submission/error flags to `useMutation` (updating `["auth", "me"]` on login).
- [x] 3.2 Migrate `DirectoryPage` and `useProfileData` (`IndividualProfilePage`, `CompanyProfilePage`) in `frontend/src/pages.jsx` from `useEffect`/`useState` to shared `["auth", "me"]` `useQuery`, dependent entity/profile `useQuery` (`enabled: Boolean(user)`), `401` redirect to `/login`, and `logout` `useMutation` calling `queryClient.clear()`.
- [x] 3.3 Update `frontend/test/pages.test.jsx` with a `QueryClientProvider` test wrapper (`retry: false`) and add/verify test coverage for dependent loading (no entity fetch on `401` user check) and cache clearing on logout; verify `npx vitest run test/pages.test.jsx` passes.

## 4. End-to-End Frontend Verification

- [x] 4.1 Run `npm run lint`, `npm test`, and `npm run build` in `frontend/` and verify all checks pass with zero errors.
