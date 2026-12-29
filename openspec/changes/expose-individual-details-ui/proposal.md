# Proposal

## Why

Job 1 (`expand-nmls-persistence-schema`) now stores individual license metadata (`issue_date`, `authorized_to_conduct_business`, `status_date`, `renewed_through`, `regulator_url`, `complaint_url`), `individual_license_status_history`, and `individual_office_locations` in PostgreSQL, but the backend API and React individual profile page do not yet return or display them. Exposing these records to admins brings the individual profile view to parity with the company profile view without weakening role-based permissions.

## What Changes

- Update `backend/django_service/api/nmls_queries.py` in `get_individual_profile(entity_id, is_admin)` (admin-only `related` payload):
  - Include `issue_date`, `authorized_to_conduct_business`, `status_date`, `renewed_through`, `regulator_url`, and `complaint_url` on `related.licenses`.
  - Add `related.license_status_history` sourced from `IndividualLicenseStatusHistory`, annotated with `regulator_name`, `license_type`, and `license_number` from the parent license.
  - Add `related.office_locations` sourced from `IndividualOfficeLocation`.
- Update `backend/django_service/api/schemas.py`:
  - Extend `IndividualLicenseOut` with the 6 additional optional fields.
  - Add `IndividualLicenseStatusOut` and `IndividualOfficeLocationOut` (using `OmitNullSchema`).
  - Add `license_status_history` and `office_locations` to `IndividualRelatedRecordsOut`.
- Update `frontend/src/pages/IndividualProfilePage.jsx` to render admin-only `Office Locations` and `License Status History` sections using the existing `RecordsSection` component (`defaultVisible={3}`), matching `CompanyProfilePage.jsx`. Existing `LicenseSection` already displays extra license fields inside each license's expandable details drawer, so no changes are needed to `LicenseSection.jsx` or `RecordSections.jsx`.
- Add/update backend query/view tests and verify frontend tests, lint, and build pass.

## Capabilities

### New Capabilities
- `individual-profile-extended-details`: Expose newly persisted individual license metadata, license status history, and office locations through the admin-only individual profile API and UI while keeping non-admin visibility unchanged.

### Modified Capabilities
None.

## Impact

- Modified files: `backend/django_service/api/nmls_queries.py`, `backend/django_service/api/schemas.py`, `frontend/src/pages/IndividualProfilePage.jsx`, and relevant backend/frontend tests.
- Unchanged: `LicenseSection.jsx`, `RecordSections.jsx`, `CompanyProfilePage.jsx`, `scraping.py`, `persist_entity.py`, `migrations/`, and role permissions (non-admin roles continue receiving `related: {}`).
- Prerequisite: `migrations/005_expand_nmls_schema.sql` must be applied to the PostgreSQL database before querying the expanded individual profile as an admin.
