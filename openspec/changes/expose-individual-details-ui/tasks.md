# Tasks

## 1. Backend API Queries and Response Schemas

- [x] 1.1 Update `backend/django_service/api/nmls_queries.py` (`get_individual_profile`, admin-only `related` dict) to include `issue_date`, `authorized_to_conduct_business`, `status_date`, `renewed_through`, `regulator_url`, and `complaint_url` on `licenses`, and add `license_status_history` (annotated with `regulator_name`, `license_type`, `license_number`) and `office_locations`; update `backend/django_service/api/schemas.py` (`IndividualLicenseOut`, `IndividualLicenseStatusOut`, `IndividualOfficeLocationOut`, `IndividualRelatedRecordsOut`) to match using `OmitNullSchema`.
- [x] 1.2 Update/add focused tests in `backend/django_service/api/test_nmls_queries.py` and `backend/django_service/api/test_entity_views.py` confirming admins receive the extended license fields, `license_status_history`, and `office_locations` (with nulls omitted) while non-admin roles still receive `related: {}`; run `.\.venv\Scripts\python.exe backend\django_service\manage.py test accounts api` with isolated settings (and verify no regressions).

## 2. Individual Profile UI and Verification

- [x] 2.1 Update `frontend/src/pages/IndividualProfilePage.jsx` to render admin-only `Office Locations` and `License Status History` `<RecordsSection defaultVisible={3} ... />` blocks (matching `CompanyProfilePage.jsx`) without modifying `LicenseSection.jsx` or `RecordSections.jsx`, add/update a frontend test if existing profile tests cover it, and run `npm test`, `npm run lint`, and `npm run build` in `frontend`.

## Workflow follow-up

- Confirm `migrations/005_expand_nmls_schema.sql` is applied to PostgreSQL before opening an individual profile as `admin`.
- Review, commit, and archive the completed OpenSpec changes.
