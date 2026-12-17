# Proposal

## Why

The backend currently queries NMLS PostgreSQL tables using raw SQL strings in `api/nmls_queries.py`. Replacing those raw SQL queries with unmanaged Django ORM models (`managed = False`) improves maintainability, type safety, and query composability while preserving the existing NMLS schema ownership and API contract.

## What Changes

- Define unmanaged Django ORM models (`Meta: managed = False`) in `backend/django_service/api/models.py` mapping the existing NMLS tables (`individuals`, `individual_names`, `individual_licenses`, `individual_regulatory_actions`, `companies`, `company_names`, `company_licenses`, `company_license_trade_names`, `company_license_status_history`, `company_regulatory_actions`, `regulators`, `resident_agents`, `employment_relationships`).
- Rewrite `list_individuals`, `list_companies`, `get_individual_profile`, and `get_company_profile` in `backend/django_service/api/nmls_queries.py` to use Django ORM `QuerySet`s instead of raw SQL cursors.
- Preserve existing API routes, role-based projections, `is_admin` field allowlists, ordering, null omission, and JSON responses in `api/entity_router.py` and `api/schemas.py`.
- Keep `migrations/003_nmls_scraping_schema.sql`, `migrations/004_company_nmls_details.sql`, and `scraping.py` as the sole owners of NMLS table DDL and scraping; no Django migrations are generated for NMLS tables.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. This is an internal data-access refactor with no externally observable API or behavioral changes (`skip_specs: true`).

## Impact

- `backend/django_service/api/models.py` (new unmanaged ORM models)
- `backend/django_service/api/nmls_queries.py` (ORM `QuerySet` implementation replacing raw SQL)
- `backend/django_service/api/test_entity_views.py` / new ORM query tests (verifying ordering, projections, and `makemigrations --check --dry-run`)
- No changes to frontend code, API endpoints, OpenAPI schema, or PostgreSQL NMLS tables.
