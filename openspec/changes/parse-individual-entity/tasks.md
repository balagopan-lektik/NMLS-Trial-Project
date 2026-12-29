# Tasks

## 1. Individual Identity and Structured Names

- [x] 1.1 Add name-splitting (`_split_name`) and structured name-list (`_individual_names`) helpers in `scraping.py` producing `first_name`, `middle_name`, `last_name`, `display_name`, and `names` (`LEGAL`, `OTHER`, `PRIOR_OTHER`, `PRIOR_LEGAL`), and verify with unit tests in `test_scraping.py` covering 1-, 2-, and 3+ token names, suffixes, placeholders, and duplicate suppression.
- [x] 1.2 Update `parse_entity_html()` in `scraping.py` to return the `individual` dictionary aligned with `Individual` model field names (`nmls_id`, `first_name`, `middle_name`, `last_name`, `display_name`, `phone`, `fax`, `other_names`, `prior_other_names`, `prior_legal_names`, `has_regulatory_actions`) plus `names`, and verify summary validation (missing summary, mismatched NMLS ID, tooltip stripping, and placeholder normalization) via `unittest` in `test_scraping.py`.

## 2. Schema-Aligned Federal Registrations and State Licenses

- [x] 2.1 Update `_detail_fields()`, `_federal_registrations()`, and `_state_licenses()` in `scraping.py` to use `IndividualLicense`-aligned keys (`regulator_name`, `license_type`, `license_status`, `license_number`, `original_issue_date`, `expiration_date`, `issue_date`) and `company_nmls_id` / `company_legal_name` on representation rows while retaining supplemental fields (`regulator_url`, `complaint_url`, `authorized_to_conduct_business`, `status_date`, `renewed_through`, `current_representation`, `previous_representation`, `status_history`), and verify with unit tests in `test_scraping.py`.
- [x] 2.2 Add unit tests in `test_scraping.py` verifying non-fatal warning paths for missing federal registration/state license sections, missing detail rows, unrecognized dates, and represented companies without an NMLS ID.

## 3. Employment Relationships, Office Locations, and Regulatory Actions

- [x] 3.1 Implement standalone employment history parsing and representation merging/deduplication (`employment_relationships` aligned with `EmploymentRelationship`: `company_nmls_id`, `company_legal_name`, `authorization_status`, `is_active`, `start_date`, `end_date`) in `scraping.py`, and verify active/prior mapping, deduplication, and representation-only fallback with unit tests in `test_scraping.py`.
- [x] 3.2 Implement optional office location section extraction (`office_locations`) in `scraping.py`, and verify populated rows, missing cells normalized to `None`, and silent empty list when absent via unit tests in `test_scraping.py`.
- [x] 3.3 Implement individual regulatory action section extraction (`regulatory_actions` aligned with `IndividualRegulatoryAction`: `action_source`, `authority_type`, `action_type`, `issue_date`, `summary`, `source_url`) in `scraping.py`, keeping the warning when `has_regulatory_actions` is `True` and no rows are extracted, and verify all three branches (extracted rows, indicated-but-unextractable warning, none) with unit tests in `test_scraping.py`.

## 4. Remove `expand_dropdowns` and Update Tests

- [x] 4.1 Remove `expand_dropdowns(page)` and its call in `process_entity()` from `scraping.py`, and remove the two `patch.object(scraping, "expand_dropdowns")` wrappers in `test_scraping.py` (`test_cleared_challenge_allows_entity_parsing` and `test_selects_individual_and_company_urls`); verify `process_entity()` reads `page.content()` directly after load/CAPTCHA clearance and both tests pass.

## 5. Documentation and Integration Verification

- [x] 5.1 Update `README.md` under `Standalone scraper` to note the structured, model-aligned in-memory individual entity output (and confirm no database writes occur), and verify the documentation matches the returned keys from `parse_entity_html()`.
- [x] 5.2 Run the full scraper unit test suite (`.\.venv\Scripts\python.exe -m unittest test_scraping.py`) and verify all existing CAPTCHA/entity-selection tests and new individual parser tests pass without regressions.
- [x] 5.3 Check `git diff scraping.py` to confirm no changes were made to CAPTCHA solving, terms acceptance, `COMPANY` handling beyond the existing guard, Django backend code, or frontend code, and that no references to `expand_dropdowns` remain in `scraping.py` or `test_scraping.py`.
