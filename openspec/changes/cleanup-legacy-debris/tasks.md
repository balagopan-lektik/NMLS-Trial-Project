# Tasks

## 1. Remove tracked legacy files and empty stubs

- [x] 1.1 Remove `queries.sql` and the empty `public/` directory, and verify `git status` shows only those removals.
- [x] 1.2 Remove legacy user/session SQL scripts (`migrations/001_enforce_user_roles.sql`, `migrations/002_normalize_user_roles.sql`, `migrations/005_fastapi_sessions.sql`) while retaining `migrations/003_nmls_scraping_schema.sql` and `migrations/004_company_nmls_details.sql`; verify only `003` and `004` remain in `migrations/`.
- [x] 1.3 Remove empty Django `startapp` stubs (`backend/django_service/accounts/views.py`, `backend/django_service/api/models.py`, `backend/django_service/api/admin.py`) and verify `manage.py check` passes with no import errors.

## 2. Clean untracked caches and resync Python environment

- [x] 2.1 Remove `.pytest_cache/`, root `__pycache__/`, and unused `backend/.env`, and verify root `.env` and `.env.example` remain intact.
- [x] 2.2 Re-sync `.venv` against `backend/requirements.txt` (uninstalling leftover `fastapi`, `uvicorn`, `drf-spectacular`, `pytest`, `pytest-django`, and unused transitive packages) and verify `pip check` passes with no broken requirements.

## 3. Archive completed OpenSpec changes and verify

- [x] 3.1 Archive completed changes in `openspec/changes/` (including `replace-drf-with-django-ninja`) and verify `openspec list --json` reflects the cleaned active change list.
- [x] 3.2 Run `manage.py test accounts api` against the disposable PostgreSQL test database and `npm test && npm run build` in `frontend/`, verifying all backend and frontend checks pass after cleanup.
