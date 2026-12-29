# Tasks

## 1. Shared Company Normalization Helpers

- [x] 1.1 Add `_int()` (comma-stripping integer parser with non-fatal warnings), `_absolute_url()` (resolving relative NMLS paths and returning `None` for `#` fragments), and `_split_company_name_list()` / `_company_names()` (preserving corporate suffixes such as `Inc.`, `LLC`, `Corp.` and emitting deduplicated `OTHER_TRADE`, `PRIOR_OTHER_TRADE`, `PRIOR_LEGAL` records only) in `scraping.py`, and verify with unit tests in `test_scraping.py` covering valid/invalid integers, relative/absolute/fragment URLs, corporate suffixes, long trade-name strings, and duplicate suppression.

## 2. Company Summary and Branch Metadata Extraction

- [x] 2.1 Add `_company_summary()` and `_company_branch_summary()` helpers in `scraping.py` extracting all `Company` model fields (`nmls_id`, `legal_name`, `trade_name`, `phone`, `fax`, `website`, `street_address`, `mailing_address`, `toll_free_number`, `email`, `sponsored_mlos`, `fiscal_year_end`, `formed_in`, `date_formed`, `stock_symbol`, `business_structure`, `has_regulatory_actions`, `active_branch_count`, `inactive_branch_count`, `branches_url`) with case-insensitive label matching, placeholder normalization, and no `page_title` key, and verify with unit tests in `test_scraping.py` covering populated summaries, placeholders, comma-formatted branch counts, missing branch summary (no warning), malformed `date_formed`/`sponsored_mlos` warnings, and intentional omission of `page_title`.

## 3. Company State Licenses, Regulators, Resident Agents, Trade Names, and Status History

- [x] 3.1 Add `_company_licenses()` (and detail/resident-agent/status-history helpers) in `scraping.py` extracting active and inactive company license rows into `CompanyLicense`-aligned dictionaries (`nmls_license_record_id`, `license_name`, `license_number`, `authorized_to_conduct_business`, `is_active`, `original_issue_date`, `license_status`, `status_date`, `renewed_through`) with nested `regulator` (`name`, `home_url`, `complaint_url`), `resident_agent` (`company_name`, `agent_name`, `title`, `address`, `phone`, `fax` or `None`, handling `Resident Agent` / `Registered Agent` / `Registred Agent` labels), `trade_names`, and `status_history` (`start_date`, `end_date`, `end_status_label`, `authorized_to_conduct_business`), and verify with unit tests in `test_scraping.py` covering collapsed active and inactive sections, `licenseDetails_<id>` parsing, open-ended `Present` / `Not Currently Authorized` histories, missing resident agent/trade names, and missing sections/record IDs/details warnings.

## 4. Company Regulatory Actions and `parse_entity_html()` Integration

- [x] 4.1 Add `_company_regulatory_actions()` in `scraping.py` extracting `CompanyRegulatoryAction`-aligned rows (`regulator_name`, `regulator_url`, `action_type`, `action_date`, `multi_state_action_id`, `docket_number`, `document_title`, `document_url`) and wire the `entity_type == "COMPANY"` branch in `parse_entity_html()` to return `entity_type`, `nmls_id`, `company`, `names`, `licenses`, `regulatory_actions`, and `warnings`, replacing `test_company_page_keeps_minimal_stub` in `test_scraping.py` with unit tests covering extracted action rows, indicated-but-unextractable warning, `None` actions, validation errors, and full company payload structure.
- [x] 4.2 Update `README.md` under `Standalone scraper` to document the structured, model-aligned in-memory `COMPANY` entity output keys alongside `INDIVIDUAL` (confirming no database writes occur) and verify the documented keys match `parse_entity_html()`.

## 5. Integration Verification

- [x] 5.1 Run the full scraper unit test suite (`.\.venv\Scripts\python.exe -m unittest test_scraping.py`) and verify all existing OCR/CAPTCHA, entity-selection, and `INDIVIDUAL` parser tests pass alongside the new `COMPANY` parser tests without regressions.
- [x] 5.2 Inspect `git diff` to confirm changes are limited to `scraping.py`, `test_scraping.py`, and `README.md`, with no changes to `INDIVIDUAL` parsing behavior, CAPTCHA solving, terms acceptance, Django backend files, migrations, or frontend code.
