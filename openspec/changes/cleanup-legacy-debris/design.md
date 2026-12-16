# Design

## Context

See `proposal.md` for motivation and scope. The repository has already migrated from pre-Django SQL scripts and FastAPI/DRF to Django Ninja + React/Vite + standalone `scraping.py`. Several legacy files, empty folders, local caches, unarchived OpenSpec changes, and unused `.venv` packages remain.

## Goals / Non-Goals

**Goals:**
- Remove only verified unused debris from pre-Django, FastAPI, and DRF implementations.
- Leave NMLS database schemas (`migrations/003_nmls_scraping_schema.sql`, `migrations/004_company_nmls_details.sql`), `scraping.py`, Django Ninja backend, and React/Vite frontend intact and passing tests.

**Non-Goals:**
- Drop or alter PostgreSQL tables in any live database.
- Modify `backend/README.md` or `README.md` unless a removed file is referenced (none are).

## Decisions

### Retain NMLS SQL schemas and standalone scraper
Keep `migrations/003_nmls_scraping_schema.sql`, `migrations/004_company_nmls_details.sql`, and `scraping.py` untouched because `api/nmls_queries.py` and the documented database setup depend on them.

### Remove legacy user/session SQL and empty stubs
Delete `queries.sql`, `public/`, `migrations/001_enforce_user_roles.sql`, `migrations/002_normalize_user_roles.sql`, `migrations/005_fastapi_sessions.sql`, and the empty Django `startapp` stubs (`accounts/views.py`, `api/models.py`, `api/admin.py`). Removing `001`/`002`/`005` assumes no rollback to the legacy FastAPI backend is needed.

### Re-sync `.venv` instead of deleting it
Uninstall packages not in `backend/requirements.txt` (such as `fastapi`, `uvicorn`, `drf-spectacular`, `pytest`, `pytest-django`) or recreate `.venv` from `backend/requirements.txt`, then run `manage.py test accounts api` and `npm test && npm run build` to verify nothing depended on them.

### Archive completed OpenSpec changes
Use `openspec archive` for completed changes in `openspec/changes/` so only active/relevant changes remain unarchived.

## Risks / Trade-offs

- [Removing `001`/`002`/`005` SQL scripts drops the legacy FastAPI schema scripts from `HEAD`] → Recoverable from git history if ever needed.
- [Removing `accounts/views.py`, `api/models.py`, or `api/admin.py` could break implicit imports] → Grep for references and run `manage.py check` and `manage.py test accounts api` after removal.
- [Re-syncing `.venv` could remove a package needed by `scraping.py`] → Verify `scraping.py` syntax/imports or keep/check its requirements before uninstalling.
