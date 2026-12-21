# Design

## Context

See `proposal.md` for motivation. The frontend (`frontend/src/`) currently uses a custom `fetch` wrapper in `api.js` and imperative `useEffect`/`useState` hooks in `pages.jsx`. Tests in `frontend/test/api.test.js` inject a mock `fetchImpl` into `createApiClient`, while `frontend/test/pages.test.jsx` spies on `api.*` methods and renders page components directly inside `MemoryRouter`.

## Goals / Non-Goals

**Goals:**
- Replace `fetch` in `frontend/src/api.js` with an Axios instance while preserving `createApiClient`, `ApiError`, and all existing `api.*` method signatures.
- Replace `useEffect`/`useState` data fetching and manual submission flags in `frontend/src/pages.jsx` with TanStack Query (`useQuery` and `useMutation`).
- Share a `["auth", "me"]` query across protected pages and gate entity/profile queries on `enabled: Boolean(user)` (sequential Option B).
- Keep all existing unit and integration tests passing with equivalent coverage.

**Non-Goals:**
- Changing backend endpoints, cookie names, or CSRF semantics.
- Adopting TypeScript or changing React Router routes/UI markup.

## Decisions

### 1. Axios instance with request/response interceptors
- **Decision**: Use `axios.create({ baseURL, withCredentials: true, headers: { Accept: "application/json" } })` inside `createApiClient({ baseUrl, adapter })`.
- **Request interceptor**: For `POST`/`PUT`/`PATCH`/`DELETE` requests (excluding `/api/auth/csrf` itself if ever called with such a method), await `bootstrapCsrfToken()` and set `X-CSRF-Token`.
- **Response interceptor**:
  - On success: handle `204` (`undefined`), validate `content-type` includes `application/json`, and update `csrfToken` on `/api/auth/login` or clear it on `/api/auth/logout`.
  - On error: if `status === 401`, `!config._retry`, and path is not in `AUTH_PATHS_WITHOUT_REFRESH`, set `config._retry = true`, await single-flight `refreshSession()`, and re-execute `instance(config)`. Otherwise normalize `AxiosError` into `ApiError(status, detail)`.
- **Alternative considered**: Keeping `fetch` and only adding TanStack Query. Rejected because Axios interceptors cleanly encapsulate CSRF injection, retry-once refresh, and error normalization.
- **Testing**: Accepting an optional Axios `adapter` in `createApiClient` lets `api.test.js` test the real Axios interceptors deterministically without `fetch` or network calls.

### 2. TanStack Query `QueryClient` configuration and error handling
- **Decision**: Provide a `QueryClient` in `frontend/src/main.jsx` with `defaultOptions.queries.retry` configured to skip retries on `ApiError` with `status < 500` (so `401`/`403`/`404` fail immediately) and retry transient/5xx errors up to 2 times.
- **Alternative considered**: Default `retry: 3`. Rejected because retrying `401` three times delays the redirect to `/login` and triggers unnecessary refresh attempts.

### 3. Dependent queries (`enabled: Boolean(user)`) and cache clearing
- **Decision**:
  - Protected pages (`DirectoryPage`, `IndividualProfilePage`, `CompanyProfilePage`) use `useQuery({ queryKey: ["auth", "me"], queryFn: api.getCurrentUser })`.
  - Entity/profile queries use `enabled: Boolean(userQuery.data)` so unauthenticated visitors redirect to `/login` immediately after `["auth", "me"]` returns `401` without firing a second request.
  - `useEffect` watches `userQuery.error` and `dataQuery.error` to `navigate("/login", { replace: true })` on `401 ApiError`.
  - `login` mutation updates or invalidates `["auth", "me"]`; `logout` mutation calls `queryClient.clear()` before navigating to `/login`.
- **Alternative considered**: Parallel queries (`["auth", "me"]` + `["entities"]` simultaneously). Deferred in favor of dependent queries per user preference to match existing sequential auth-first behavior.

### 4. Test wrapper for `pages.test.jsx`
- **Decision**: Add a `renderWithQueryClient` helper in `frontend/test/pages.test.jsx` that creates a fresh `QueryClient({ defaultOptions: { queries: { retry: false } } })` per test and wraps `MemoryRouter` in `QueryClientProvider`. Existing `vi.spyOn(api, ...)` mocks remain compatible.

## Risks / Trade-offs

- **Stale auth cache across tests** -> Creating a new `QueryClient` per test in `renderWithQueryClient` isolates test runs completely.
- **Axios response interceptor re-entry during refresh** -> Calling `/api/auth/refresh` must not trigger the `401` refresh branch again; guarding with `!AUTH_PATHS_WITHOUT_REFRESH.has(path)` and `config._retry = true` prevents loops.
