# Proposal

## Why

The frontend currently relies on raw `fetch` with manual request/refresh plumbing in `frontend/src/api.js` and imperative `useEffect`/`useState` data-loading boilerplate in `frontend/src/pages.jsx`. Migrating to **Axios** and **TanStack Query** centralizes HTTP/CSRF/refresh handling in Axios interceptors and replaces manual loading/error/caching state with declarative queries and mutations.

## What Changes

- Add `axios` and `@tanstack/react-query` dependencies to `frontend/package.json`.
- Refactor `createApiClient` in `frontend/src/api.js` to use an Axios instance (`withCredentials: true`) with request/response interceptors for `X-CSRF-Token` injection, single-flight `401` session refresh + retry, and `ApiError` normalization.
- Wrap the application root in `frontend/src/main.jsx` with `QueryClientProvider` configured so client-side `4xx` errors (`ApiError`) are not retried.
- Replace `useEffect` + `useState` fetching and manual form submission state in `frontend/src/pages.jsx` with TanStack Query `useQuery` and `useMutation` hooks, sharing a `["auth", "me"]` query and keeping entity/profile queries dependent on an authenticated user (`enabled: Boolean(user)`), while clearing the query cache on logout.
- Update `frontend/test/api.test.js` and `frontend/test/pages.test.jsx` to test the Axios client and TanStack Query-backed pages.

## Capabilities

### New Capabilities
- `frontend-data-fetching`: Frontend HTTP transport (credentials, CSRF, single-flight refresh, error normalization) and client-side query/mutation caching, dependent loading, and session cache invalidation.

### Modified Capabilities
<!-- None: no existing specs in openspec/specs/ -->

## Impact

- **Dependencies**: `frontend/package.json` (`axios`, `@tanstack/react-query`).
- **Source**: `frontend/src/api.js`, `frontend/src/main.jsx`, `frontend/src/pages.jsx`.
- **Tests**: `frontend/test/api.test.js`, `frontend/test/pages.test.jsx`.
- **Backend**: No backend API changes required; existing cookie-based JWT + CSRF endpoints remain unchanged.
