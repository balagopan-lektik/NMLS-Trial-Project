# Proposal

## Why

The repository still contains files, empty directories, local caches, and installed packages left over from earlier pre-Django, FastAPI, and DRF implementations. Removing this unused debris now keeps the workspace aligned with the active Django Ninja, React/Vite, and standalone NMLS scraper architecture.

## What Changes

- Remove tracked legacy files no longer used by the active application: `queries.sql`, `public/`, `migrations/001_enforce_user_roles.sql`, `migrations/002_normalize_user_roles.sql`, `migrations/005_fastapi_sessions.sql`, and empty Django `startapp` stubs (`backend/django_service/accounts/views.py`, `backend/django_service/api/models.py`, `backend/django_service/api/admin.py`).
- Clean untracked local leftovers: `.pytest_cache/`, root `__pycache__/`, and unused `backend/.env`, and re-sync `.venv` against `backend/requirements.txt` so leftover FastAPI/DRF/pytest packages are uninstalled.
- Archive completed OpenSpec changes in `openspec/changes/`.
- Retain all active NMLS schema and scraping files (`migrations/003_nmls_scraping_schema.sql`, `migrations/004_company_nmls_details.sql`, `scraping.py`), root `.env`/`.env.example`, and all Django Ninja and React/Vite application code.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. This is a workspace cleanup with no behavioral or requirement changes (`skip_specs: true`).

## Impact

- Repository root, `migrations/`, `backend/django_service/`, local `.venv`, and `openspec/changes/` housekeeping.
- No changes to API behavior, frontend behavior, database schemas used by Django or NMLS, or setup documentation.
