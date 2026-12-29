# Design

## Context

See [proposal.md](./proposal.md) for motivation and scope.

Current repository state observed during planning:
- `scraping.py` contains uncommitted edits replacing the old generic table/`<dt>/<dd>` dump with a structured `INDIVIDUAL` parser using `BeautifulSoup`, returning `entity_type`, `nmls_id`, `warnings`, `attributes`, `federal_registrations`, and `state_licenses`.
- `scraping.py` currently names several fields differently from the Django/PostgreSQL models (`full_name`, `license_name`, `registration_name`, `registration_status`), leaves `regulatory_actions` unextracted (warning only), and does not extract standalone employment history or office location tables.
- The authoritative schema for individual entities lives in `migrations/003_nmls_scraping_schema.sql` and `backend/django_service/api/models.py` (`Individual`, `IndividualName`, `IndividualLicense`, `IndividualRegulatoryAction`, `EmploymentRelationship`). `backend/django_service/api/nmls_queries.py` also exposes `display_name` as the composed full name.
- No saved NMLS HTML fixture files exist in the repository (`frontend/index.html` is the only `.html` file).
- An earlier archived change (`openspec/changes/archive/2026-12-16-comprehensive-entity-parsing`) specified a generic table dump, but it is not promoted to `openspec/specs/`. Only `automated-captcha-solver` currently exists under `openspec/specs/`.

## Goals / Non-Goals

**Goals:**
- Define a single, predictable return shape from `parse_entity_html()` for `INDIVIDUAL` pages whose core field names match the Django/PostgreSQL `Individual` models directly so a future persistence layer can map records without renaming core keys.
- Preserve supplemental scraped NMLS details (`regulator_url`, `complaint_url`, `authorized_to_conduct_business`, `status_date`, `renewed_through`, `current_representation`, `previous_representation`, `status_history`, `office_locations`) that are present in the HTML even when the current database schema does not yet have columns for them.
- Extend parsing cleanly to extract `names`, `employment_relationships`, `office_locations`, and `regulatory_actions` with graceful degradation when sections differ or are absent.
- Keep parsing deterministic, pure (no I/O, no database calls), and fully unit-testable with representative HTML fixtures in `test_scraping.py`.
- Simplify `process_entity()` by removing `expand_dropdowns(page)` since all entity details are already loaded in the HTML.

**Non-Goals:**
- Persisting scraped data into PostgreSQL or importing Django modules from `scraping.py`.
- Changing SQL migrations, Django models, API schemas, or React components.
- Implementing `COMPANY` entity HTML parsing beyond preserving the summary validation guard and `entity_type` detection.
- Modifying CAPTCHA solving or terms acceptance logic in `scraping.py`.

## Decisions

### 1. Output Dictionary Shape Aligned With Django/PostgreSQL Models

Return structure for `entity_type == "INDIVIDUAL"`:

```python
{
    "entity_type": "INDIVIDUAL",
    "nmls_id": "2738527",
    "individual": {
        "nmls_id": "2738527",
        "first_name": "Jane",
        "middle_name": "Q.",
        "last_name": "Doe",
        "display_name": "Jane Q. Doe",
        "phone": "(555) 123-4567",
        "fax": None,
        "other_names": None,
        "prior_other_names": None,
        "prior_legal_names": None,
        "has_regulatory_actions": False,
    },
    "names": [
        {"name": "Jane Q. Doe", "name_type": "LEGAL"},
        # {"name": "...", "name_type": "OTHER" | "PRIOR_OTHER" | "PRIOR_LEGAL"}
    ],
    "federal_registrations": [
        {
            "regulator_name": None,  # or primary regulator when present
            "license_type": "...",   # from Registration Name cell
            "license_status": "...", # from Registration Status / Status detail
            "license_number": "...",
            "original_issue_date": "YYYY-MM-DD",
            "expiration_date": None,
            "issue_date": None,
            # Supplemental NMLS fields:
            "authorized_to_conduct_business": True,
            "status_date": "YYYY-MM-DD",
            "renewed_through": "...",
            "current_representation": [...],
            "previous_representation": [...],
            "status_history": [...],
        }
    ],
    "state_licenses": [
        {
            "regulator_name": "...",
            "license_type": "...",   # from License Name cell
            "license_status": "...",
            "license_number": "...",
            "original_issue_date": "YYYY-MM-DD",
            "expiration_date": None,
            "issue_date": None,
            # Supplemental NMLS fields:
            "regulator_url": "...",
            "complaint_url": "...",
            "authorized_to_conduct_business": True,
            "status_date": "YYYY-MM-DD",
            "renewed_through": "...",
            "current_representation": [...],
            "previous_representation": [...],
            "status_history": [...],
        }
    ],
    "employment_relationships": [
        {
            "company_nmls_id": "...",
            "company_legal_name": "...",
            "authorization_status": "...",
            "is_active": True,
            "start_date": "YYYY-MM-DD",
            "end_date": None,
        }
    ],
    "office_locations": [
        {
            "company_name": "...",
            "company_nmls_id": "...",
            "street_address": "...",
            "city_state_zip": "...",
            "phone": "...",
        }
    ],
    "regulatory_actions": [
        {
            "action_source": "...",
            "authority_type": "...",
            "action_type": "...",
            "issue_date": "YYYY-MM-DD",
            "summary": "...",
            "source_url": "...",
        }
    ],
    "warnings": [],
}
```

- **Rationale**: Grouping top-level keys as `individual`, `names`, `federal_registrations`, `state_licenses`, `employment_relationships`, `office_locations`, and `regulatory_actions` mirrors `IndividualProfileAdminOut` / `api/models.py` directly, while preserving the separation between federal registrations and state licenses that NMLS HTML renders distinctly.
- **Alternative considered**: Keeping `attributes` + `full_name` + `registration_name`/`license_name`. Rejected because it forces downstream mapping and diverges from the user's choice to align with the Django/PostgreSQL models.
- **Alternative considered**: Dropping supplemental fields not present in `individual_licenses` (e.g., `status_history`, `complaint_url`). Rejected because it loses useful scraped information already parsed from the HTML.

### 2. Name Parsing Heuristic (`first_name`, `middle_name`, `last_name`)

- Normalize whitespace in the summary `<p class="individual">` text and store it verbatim as `display_name`.
- Split `display_name` conservatively into `first_name`, `middle_name`, and `last_name`:
  - 1 token: `first_name = token`, others `None`.
  - 2 tokens: `first_name = t0`, `middle_name = None`, `last_name = t1`.
  - 3+ tokens: `first_name = t0`, `middle_name = " ".join(t1:-1)`, `last_name = t[-1]`, handling common trailing suffixes (e.g., `Jr.`, `Sr.`, `II`, `III`, `IV`) by keeping them attached to `last_name`.
- Build `names` by adding `LEGAL` for `display_name` (when non-empty) and splitting `other_names`, `prior_other_names`, and `prior_legal_names` on `;` or newlines (and falling back cleanly to `,` only when items are not suffix-like), trimming blanks, and preserving order without duplicates per `(name_type, name)`.
- **Alternative considered**: Using a third-party name-parsing library (`nameparser`). Rejected to avoid adding dependencies for a straightforward standalone script.

### 3. Unified Detail-Row Parsing With Model-Aligned Keys

- Reuse the existing `_labelled_values()`, `_detail_fields()`, and `_status_history()` helpers in `scraping.py`.
- Normalize represented company entries using `company_nmls_id`, `company_legal_name`, `company_name`, `regulator`, `regulator_url`, `start_date`, and `end_date` so both embedded license representations and top-level `employment_relationships` share the same identifiers.
- For federal registrations, keep `license_status` preferring the detail row's `Status` when present and falling back to the summary row's status cell.

### 4. Standalone Employment History, Office Locations, and Regulatory Actions

- **Employment relationships**:
  - Parse any standalone Employment History table (matched via section heading/table headers such as `Company Name`, `NMLS ID`, `Start Date`, `End Date`, `Status` / `Authorization`) first.
  - Determine `is_active` from an explicit active/end status (`end_date is None` and not marked inactive/previous/terminated).
  - Deduplicate and merge any represented companies extracted from `federal_registrations` and `state_licenses` (keyed by `(company_nmls_id or company_legal_name, start_date, end_date, is_active)`) so `employment_relationships` is populated even on pages that only expose sponsorships inside license detail rows.
- **Office locations**:
  - Look up an Office Locations section/table (by heading or column headers such as `Office` / `Address` / `Street`). If present, parse rows into normalized dictionaries with missing cells as `None`. If absent, return `[]` with no warning because not every individual has listed offices.
- **Regulatory actions**:
  - Locate a Regulatory Actions section/table (by heading or anchor/container containing `Regulatory Actions`). Extract rows into `IndividualRegulatoryAction`-aligned dictionaries (`action_source`, `authority_type`, `action_type`, `issue_date`, `summary`, `source_url`), capturing any document/detail hyperlink as `source_url`.
  - If `has_regulatory_actions` is `True` (summary does not start with `"none"`) and no action rows are parsed, return `regulatory_actions: []` and append `"Regulatory action details are not extracted"` to `warnings`.
  - If `has_regulatory_actions` is `False`, return `regulatory_actions: []` with no warning.

### 5. Section Lookup & Graceful Degradation

- Because no real saved HTML fixtures exist in the repository for individual Employment History, Office Locations, or Regulatory Actions tables, keep section-finder helpers isolated and header-driven (`_find_section_table` / `_find_table`) rather than coupled to fragile ASP.NET `ctl00_...` IDs.
- Preserve existing `warnings` behavior for missing federal registration/state license sections, missing detail rows, unrecognized dates, and representations lacking an NMLS ID.
- Note on `has_actions` / `COMPANY` pages: `parse_entity_html()` still validates `div.summary` and `p.individual`/`p.company` and verifies `page_id == nmls_id`; for `entity_type == "COMPANY"`, it continues returning the minimal stub (`entity_type`, `nmls_id`, `warnings`).

### 6. Remove `expand_dropdowns(page)` From Scraper Flow

- Delete `expand_dropdowns(page)` from `scraping.py` and remove its call from `process_entity()`, so `process_entity()` proceeds straight from page load / CAPTCHA clearance to `page.content()` and `parse_entity_html()`.
- Remove the two `with patch.object(scraping, "expand_dropdowns"):` wrappers in `test_scraping.py` (`test_cleared_challenge_allows_entity_parsing` and `test_selects_individual_and_company_urls`).
- **Rationale**: All target data is already present in the loaded HTML DOM (including collapsed rows), and `parse_entity_html()` ignores CSS visibility. Removing `expand_dropdowns()` eliminates an index-shifting bug on live `aria-expanded='false'` locators, unnecessary 400ms waits, and the risk of clicking unrelated page controls.
- **Alternative considered**: Fixing and keeping `expand_dropdowns()` with NMLS-specific selectors. Rejected because clicking is not needed when all information is already present in the HTML.

## Risks / Trade-offs

- **Unverified live HTML markup for newer sections** → Because no saved HTML fixtures exist in the repo for Employment History, Office Locations, or Regulatory Actions tables on NMLS Consumer Access, selectors are based on observed NMLS Consumer Access table patterns and existing `scraping.py` helpers. Mitigation: isolate each section extractor in its own helper, fail gracefully with `warnings` instead of exceptions, and validate against a live/saved HTML sample during or right after implementation.
- **Name-splitting edge cases (multi-word last names, suffixes, hyphenated names)** → Heuristic splitting may misclassify unusual names. Mitigation: always preserve the exact `display_name` string and `LEGAL` entry in `names`, and document the heuristic in unit tests.
- **Uncommitted changes already in `scraping.py`** → `scraping.py` currently has uncommitted edits using `attributes` / `full_name` / `registration_name` / `license_name`. Mitigation: refine those functions in place rather than rewriting from scratch, keeping `solve_captcha()` and URL/CAPTCHA gate checks in `process_entity()` untouched while removing `expand_dropdowns()`.
