# Design

## Context

See `proposal.md` for motivation. Job 1 (`expand-nmls-persistence-schema`) added the 5 new columns on `individual_licenses` and the unmanaged Django models `IndividualLicenseStatusHistory` and `IndividualOfficeLocation` in `backend/django_service/api/models.py`. The API already follows an admin-only `related` dict pattern in `backend/django_service/api/nmls_queries.py` and `OmitNullSchema` serialization in `backend/django_service/api/schemas.py`. On the frontend, `CompanyProfilePage.jsx` already renders `related.license_status_history` via `<RecordsSection defaultVisible={3} ... />`, and `LicenseSection.jsx` already places any license field outside `LICENSE_SUMMARY_FIELDS` into the expandable "More details" drawer.

## Goals / Non-Goals

**Goals:**
- Surface every newly persisted individual field/table to admins with minimal diff.
- Preserve exact parity with `CompanyProfilePage.jsx` layout and existing role-based permissions.

**Non-Goals:**
- Modifying `LicenseSection.jsx`, `RecordSections.jsx`, `CompanyProfilePage.jsx`, or styling.
- Exposing extended license metadata, status history, or office locations to non-admin roles.
- Changing scraper, persistence, or migration files.

## Decisions

### Follow the existing `CompanyLicenseStatusHistory` query and schema pattern
In `backend/django_service/api/nmls_queries.py` (`get_individual_profile`, inside `if is_admin:`):
- Add `issue_date`, `authorized_to_conduct_business`, `status_date`, `renewed_through`, `regulator_url`, and `complaint_url` to `IndividualLicense` `.values(...)`.
- Query `IndividualLicenseStatusHistory.objects.filter(individual_license__individual_id=entity_id)` annotated with `regulator_name=F("individual_license__regulator_name")`, `license_type=F("individual_license__license_type")`, and `license_number=F("individual_license__license_number")`, ordered by `("individual_license_id", F("start_date").asc(nulls_last=True), "id")`.
- Query `IndividualOfficeLocation.objects.filter(individual_id=entity_id)` ordered by `("company_name", "id")`.

In `backend/django_service/api/schemas.py`:
- Extend `IndividualLicenseOut` with optional `issue_date`, `authorized_to_conduct_business`, `status_date`, `renewed_through`, `regulator_url`, and `complaint_url`.
- Add `IndividualLicenseStatusOut(OmitNullSchema)` and `IndividualOfficeLocationOut(OmitNullSchema)`.
- Add `license_status_history` and `office_locations` as optional lists on `IndividualRelatedRecordsOut`.
- *Alternative considered*: Nesting `status_history` inside each `IndividualLicenseOut` entry — rejected because `CompanyProfilePage.jsx` and `CompanyRelatedRecordsOut` already use a flat `related.license_status_history` list with parent license annotations, letting us reuse `RecordsSection` unchanged.

### Reuse `RecordsSection` and `LicenseSection` directly
In `frontend/src/pages/IndividualProfilePage.jsx`, render two admin-only `<RecordsSection>` blocks with `defaultVisible={3}`:
- `Office Locations` from `related.office_locations ?? []`
- `License Status History` from `related.license_status_history ?? []`
No edits to `LicenseSection.jsx` or `RecordSections.jsx` are needed; `OmitNullSchema` guarantees null fields are excluded cleanly from cards.

## Risks / Trade-offs

- [Querying `individual_licenses`, `individual_license_status_history`, and `individual_office_locations` requires `migrations/005_expand_nmls_schema.sql` to be applied in Postgres] -> Documented as a prerequisite; admin profile endpoint returns a DB error if `005` is missing.
- [Long `TEXT` URLs/addresses inside cards may wrap across lines] -> Existing `DataFields` / Tailwind layout already handles arbitrary-length company `TEXT` fields without overflowing.
