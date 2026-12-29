# Proposal

## Why

The standalone NMLS scraper in `scraping.py` (`parse_entity_html()`) now parses `INDIVIDUAL` entity pages into schema-aligned dictionaries, but for `COMPANY` pages it still returns only a minimal stub (`entity_type`, `nmls_id`, `warnings`). Completing structured `COMPANY` parsing brings parity with individual entity parsing and produces in-memory records aligned with the repository's existing Django/PostgreSQL company schema.

## What Changes

- Extend `parse_entity_html()` in `scraping.py` for `entity_type == "COMPANY"` to extract company summary profile attributes (addresses, contact details, formation metadata, sponsored MLO count, regulatory actions flag, branch summary counts, and branches URL), structured company names, active and inactive state licenses/registrations (with NMLS license record IDs, supervising regulator details, resident/registered agent contacts, license-level trade names, and status histories), and company regulatory actions directly from the loaded HTML (including collapsed detail rows).
- Align extracted field names with the existing Django/PostgreSQL NMLS company schema (`companies`, `company_names`, `regulators`, `resident_agents`, `company_licenses`, `company_license_trade_names`, `company_license_status_history`, and `company_regulatory_actions` in `backend/django_service/api/models.py` and `migrations/004_company_nmls_details.sql`).
- Keep output strictly in-memory/console (no database writes, backend changes, or frontend changes), preserving existing `INDIVIDUAL` parsing behavior and page-level validation (missing summary, mismatched NMLS ID).
- Normalize empty/`None`/`Not Provided` placeholders, dates, integers, booleans, and relative URLs gracefully, and record non-fatal `warnings` for unrecognized values, missing identifiers, or unextractable sections.
- Replace `test_company_page_keeps_minimal_stub` in `test_scraping.py` with comprehensive unit tests covering company summary extraction, structured names, active and inactive licenses with regulator/resident agent/trade names/status history, branch summary parsing, regulatory actions, and warning/error paths.
- Update `README.md` under `Standalone scraper` to document the structured `COMPANY` output alongside `INDIVIDUAL`.

## Capabilities

### New Capabilities

- `company-entity-parsing`: Structured extraction of NMLS Consumer Access company entity pages into schema-aligned dictionaries covering company profile metadata, structured names, state licenses and registrations (with regulator, resident agent, trade names, and status history), branch summary metadata, company regulatory actions, validation, and diagnostic warnings.

### Modified Capabilities

None.

## Impact

- **Affected code**: `scraping.py` (new company parsing helpers and the `COMPANY` branch in `parse_entity_html()`) and `test_scraping.py` (replacing the minimal-stub company test and adding unit tests/HTML fixtures for company parsing).
- **Documentation**: `README.md` under `Standalone scraper`.
- **Out of scope**: Database persistence/writes, Django models/migrations/API changes, frontend changes, scraping individual branch rows from the separate `/EntityDetails.aspx/Branches/<nmls_id>` endpoint, modifying `INDIVIDUAL` parsing behavior, and changing CAPTCHA solving or terms-acceptance flow.
- **Dependencies**: Uses existing `beautifulsoup4` and Python standard library (`datetime`, `re`, `urllib.parse`, `typing`); no new packages required.
