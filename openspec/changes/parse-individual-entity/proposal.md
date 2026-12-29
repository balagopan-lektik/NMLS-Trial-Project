# Proposal

## Why

The standalone NMLS scraper in `scraping.py` originally performed a generic table and `<dt>/<dd>` dump that did not reliably capture NMLS Consumer Access individual entity details, collapsed license/registration rows, represented companies, status history, or regulatory actions. Uncommitted edits in `scraping.py` began introducing structured individual parsing, but the output keys are not yet aligned with the repository's Django/PostgreSQL `Individual` models, regulatory action details and standalone employment/office sections are not extracted, and `parse_entity_html()` lacks unit test coverage.

## What Changes

- Formalize structured individual entity HTML parsing in `scraping.py` (`parse_entity_html()`) covering identity/contact summary fields, structured name records, federal registrations, state licenses, represented/sponsoring companies, license status history, employment history, office locations, and regulatory action details.
- Align extracted field names with the existing Django/PostgreSQL NMLS `Individual` schema (`individuals`, `individual_names`, `individual_licenses`, `individual_regulatory_actions`, and `employment_relationships` in `backend/django_service/api/models.py` and `migrations/003_nmls_scraping_schema.sql`), while keeping supplemental scraped attributes (such as URLs, authorization flags, status history, and office locations) clearly structured in the returned dictionary.
- Keep output strictly in-memory/console (no database writes, backend changes, or frontend changes).
- Preserve strict page validation (rejecting missing summaries and mismatched NMLS IDs), graceful normalization of empty/`None`/`Not Provided` values and dates, and non-fatal `warnings` for unrecognized values or unextractable sections.
- Add unit tests in `test_scraping.py` covering individual entity parsing across summary fields, licenses/registrations, representations, status history, employment history, office locations, regulatory actions, schema-aligned keys, and error/warning paths.
- Remove `expand_dropdowns(page)` from `scraping.py`, its call in `process_entity()`, and the corresponding `expand_dropdowns` test mocks in `test_scraping.py`, because all entity information is already present in the loaded HTML (including collapsed sections).
- **Note on existing uncommitted code**: `scraping.py` currently uses `full_name` and `license_name` / `registration_status` and omits regulatory action details and standalone employment/office sections; this change updates those names and extends extraction to match the aligned contract.

## Capabilities

### New Capabilities

- `individual-entity-parsing`: Structured extraction of NMLS Consumer Access individual entity pages into schema-aligned dictionaries covering identity and names, federal registrations, state licenses with status history, employment relationships/representations, office locations, regulatory actions, validation, and diagnostic warnings.

### Modified Capabilities

None.

## Impact

- **Affected code**: `scraping.py` (parsing functions, output structure, removing `expand_dropdowns()` and its call in `process_entity()`) and `test_scraping.py` (removing obsolete `expand_dropdowns` mocks and adding unit tests/HTML fixture strings for `parse_entity_html()`).
- **Documentation**: `README.md` if standalone scraper output notes need to mention the structured individual entity record.
- **Out of scope**: Database persistence/writes, Django models/migrations/API changes, frontend changes, company entity HTML parsing beyond keeping the page-type guard, and CAPTCHA/terms-acceptance flow changes.
- **Dependencies**: Uses existing `beautifulsoup4` and Python standard library (`datetime`, `re`/`typing`); no new packages required.
