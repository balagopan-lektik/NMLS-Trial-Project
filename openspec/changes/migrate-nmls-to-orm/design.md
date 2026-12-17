# Design

## Context

See `proposal.md` for motivation and scope. The NMLS PostgreSQL tables are created and maintained by `migrations/003_nmls_scraping_schema.sql`, `migrations/004_company_nmls_details.sql`, and `scraping.py`. `api/entity_router.py` and `api/schemas.py` consume the four functions in `api/nmls_queries.py` and expect plain dictionaries (or Pydantic-compatible attributes) matching the existing field projections, ordering, and null-omission behavior.

## Goals / Non-Goals

**Goals:**
- Map all NMLS tables used by `api/nmls_queries.py` in `api/models.py` with `managed = False` and explicit `db_table` names.
- Replace raw SQL in `api/nmls_queries.py` with Django ORM `QuerySet`s (`.values(...)`, `.annotate(...)`, `F(...)`, `OrderBy(...)`, `Greatest(...)`, `Concat(...)`) returning identical dictionary shapes and ordering.
- Keep `manage.py makemigrations --check --dry-run` reporting no changes.

**Non-Goals:**
- Generate Django migrations for NMLS tables or alter `scraping.py`.
- Change `api/entity_router.py` routes, role allowlists, or `api/schemas.py` contracts.

## Decisions

### Use unmanaged Django models (`managed = False`)
Set `managed = False` in `Meta` on every NMLS model and specify `db_table` matching `migrations/003` and `004`. This gives ORM query ergonomics without conflicting with the external SQL migrations or `scraping.py`.

### Return dictionary projections from `nmls_queries.py`
Keep `list_individuals()`, `list_companies()`, `get_individual_profile(entity_id, is_admin)`, and `get_company_profile(entity_id, is_admin)` returning the same `dict` / `list[dict]` structures using `.values(...)` / `.only(...)` + `select_related(...)`. This preserves compatibility with `entity_router.py`, `schemas.py`, and existing mocked unit tests in `test_entity_views.py`.

### Replicate PostgreSQL display-name and license ordering with ORM expressions
Use Django `Func`/`Concat`/`Trim`/`NullIf`/`Coalesce` for `display_name` / `individual_name`, `Case`/`When` for active-license priority, and `Greatest(...).desc(nulls_last=True)` / `F(...).asc(nulls_last=True)` so sort order matches the existing SQL queries.

## Risks / Trade-offs

- [Unmanaged models can drift if `003`/`004` SQL schemas change] → Document in `api/models.py` that fields mirror `migrations/003` & `004`, and test ORM queries against a test database with the NMLS schema applied.
- [Django ORM tests cannot run `QuerySet`s against NMLS tables if the disposable test DB lacks `003`/`004`] → Keep existing mocked router tests in `test_entity_views.py` and add dedicated ORM query tests that verify generated SQL / projections or run against NMLS-seeded test schemas.
