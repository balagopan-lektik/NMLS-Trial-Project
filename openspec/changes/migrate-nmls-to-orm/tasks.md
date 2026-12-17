# Tasks

## 1. Unmanaged NMLS ORM models

- [x] 1.1 Define unmanaged Django ORM models (`managed = False`, explicit `db_table`) in `backend/django_service/api/models.py` for `Regulator`, `ResidentAgent`, `Individual`, `IndividualName`, `IndividualLicense`, `IndividualRegulatoryAction`, `Company`, `CompanyName`, `CompanyLicense`, `CompanyLicenseTradeName`, `CompanyLicenseStatusHistory`, `CompanyRegulatoryAction`, and `EmploymentRelationship` matching `migrations/003_nmls_scraping_schema.sql` and `migrations/004_company_nmls_details.sql`; verify `manage.py check` passes and `manage.py makemigrations --check --dry-run` reports no changes.

## 2. Port NMLS query functions to Django ORM

- [x] 2.1 Replace raw SQL in `list_individuals()` and `list_companies()` in `backend/django_service/api/nmls_queries.py` with ORM `QuerySet`s preserving `display_name` fallback and sort order; verify with focused query tests against NMLS test schema/rows.
- [x] 2.2 Replace raw SQL in `get_individual_profile(entity_id, is_admin)` with ORM `QuerySet`s preserving narrow vs. admin projections, regulatory actions, related records, and ordering; verify both `is_admin=False` and `is_admin=True` outputs and `None` on missing IDs.
- [x] 2.3 Replace raw SQL in `get_company_profile(entity_id, is_admin)` with ORM `QuerySet`s preserving narrow vs. admin projections, joined regulator/resident-agent fields, related records, and ordering; verify both `is_admin=False` and `is_admin=True` outputs and `None` on missing IDs.

## 3. Integration verification

- [x] 3.1 Run the full backend test suite (`manage.py test accounts api`), `manage.py makemigrations --check --dry-run`, and `npm test && npm run build` in `frontend/`; verify all checks pass with no regressions or pending migrations.
