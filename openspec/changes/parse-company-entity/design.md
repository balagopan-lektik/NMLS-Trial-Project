# Design

## Context

See [proposal.md](./proposal.md) for motivation and scope.

Current repository state observed during planning:
- `scraping.py` implements full structured `INDIVIDUAL` parsing in `parse_entity_html()`, returning `entity_type`, `nmls_id`, `individual`, `names`, `federal_registrations`, `state_licenses`, `employment_relationships`, `office_locations`, `regulatory_actions`, and `warnings`. For `entity_type == "COMPANY"`, it currently returns only `{"entity_type": "COMPANY", "nmls_id": nmls_id, "warnings": []}`.
- `test_scraping.py` asserts the minimal stub behavior in `test_company_page_keeps_minimal_stub`.
- `process_entity()` in `scraping.py` already supports `ENTITY_TYPE = "COMPANY"` URLs and reads `page.content()` directly without `expand_dropdowns()`.
- The authoritative database schema for company entities lives in `migrations/004_company_nmls_details.sql` and `backend/django_service/api/models.py` (`Company`, `CompanyName`, `Regulator`, `ResidentAgent`, `CompanyLicense`, `CompanyLicenseTradeName`, `CompanyLicenseStatusHistory`, `CompanyRegulatoryAction`).
- Key schema constraints discovered in `migrations/004_company_nmls_details.sql`:
  - `companies.page_title` is intentionally absent.
  - `companies.trade_name` is `TEXT` (not `VARCHAR(255)`).
  - `company_names.name_type` CHECK constraint allows only `'OTHER_TRADE'`, `'PRIOR_OTHER_TRADE'`, and `'PRIOR_LEGAL'` (no `'LEGAL'`).
  - `company_licenses.nmls_license_record_id` is `BIGINT NOT NULL UNIQUE` (derived from `licenseDetails_<id>` in NMLS HTML).
  - `company_licenses.renewed_through` is `SMALLINT`.
  - `company_license_status_history` stores `start_date`, nullable `end_date`, nullable `end_status_label`, and `authorized_to_conduct_business`.
  - `company_regulatory_actions` uses `regulator_name`, `regulator_url`, `action_type`, `action_date`, `multi_state_action_id`, `docket_number`, `document_title`, and `document_url`.
- No saved NMLS Company HTML fixture files exist in the repository.

## Goals / Non-Goals

**Goals:**
- Return a predictable, pure, in-memory dictionary from `parse_entity_html()` for `COMPANY` pages whose keys match the Django/PostgreSQL `Company` models directly.
- Capture all company summary metadata, structured name records, active and inactive state licenses (with regulator, resident agent, trade names, and status history), branch summary metadata, and regulatory actions from loaded HTML including collapsed detail rows.
- Reuse existing `scraping.py` helpers (`_text`, `_value`, `_date`, `_link`, `_yes_no`, `_summary_fields`, `_labelled_values`, `_find_section_table`, `_table_headers_and_rows`, `_column_index`, `_cell_at`) without altering `INDIVIDUAL` parsing behavior.
- Handle missing sections, malformed dates/numbers, missing record IDs, and literal NMLS label typos (e.g., `Registred Agent`) gracefully using `warnings`.

**Non-Goals:**
- Writing scraped records to PostgreSQL or importing Django modules in `scraping.py`.
- Changing SQL migrations, Django models, API schemas, or frontend components.
- Scraping individual branch records from `/EntityDetails.aspx/Branches/<nmls_id>`.
- Changing `INDIVIDUAL` parsing output, CAPTCHA solving, or terms acceptance.

## Decisions

### 1. Output Dictionary Shape Aligned With Django/PostgreSQL Models

Return structure for `entity_type == "COMPANY"`:

```python
{
    "entity_type": "COMPANY",
    "nmls_id": "3030",
    "company": {
        "nmls_id": "3030",
        "legal_name": "Acme Lending LLC",
        "trade_name": "Acme Home Loans; Acme Mortgage",
        "phone": "(555) 123-4567",
        "fax": None,
        "website": "https://acmelending.example",
        "street_address": "100 Main St, Austin, TX 78701",
        "mailing_address": "PO Box 1, Austin, TX 78701",
        "toll_free_number": "(800) 555-0199",
        "email": "info@acmelending.example",
        "sponsored_mlos": 42,
        "fiscal_year_end": "12/31",
        "formed_in": "Delaware, United States",
        "date_formed": "2010-05-01",
        "stock_symbol": None,
        "business_structure": "Limited Liability Company",
        "has_regulatory_actions": False,
        "active_branch_count": 12,
        "inactive_branch_count": 3,
        "branches_url": "https://www.nmlsconsumeraccess.org/EntityDetails.aspx/Branches/3030",
    },
    "names": [
        {"name": "Acme Home Loans", "name_type": "OTHER_TRADE"},
        # "PRIOR_OTHER_TRADE" | "PRIOR_LEGAL"
    ],
    "licenses": [
        {
            "nmls_license_record_id": 123456,
            "license_name": "Mortgage Lender License",
            "license_number": "ML-100",
            "authorized_to_conduct_business": True,
            "is_active": True,
            "original_issue_date": "2015-03-01",
            "license_status": "Approved",
            "status_date": "2024-01-15",
            "renewed_through": 2026,
            "regulator": {
                "name": "California DFPI",
                "home_url": "https://dfpi.ca.gov",
                "complaint_url": "https://dfpi.ca.gov/complaints",
            },
            "resident_agent": {
                "company_name": "Registered Agent Inc.",
                "agent_name": "John Agent",
                "title": "Vice President",
                "address": "200 Capitol Ave, Sacramento, CA 95814",
                "phone": "(916) 555-0100",
                "fax": None,
            },
            "trade_names": ["Acme Home Loans"],
            "status_history": [
                {
                    "start_date": "2015-03-01",
                    "end_date": None,
                    "end_status_label": "Present",
                    "authorized_to_conduct_business": True,
                }
            ],
        }
    ],
    "regulatory_actions": [
        {
            "regulator_name": "Texas SML",
            "regulator_url": "https://sml.texas.gov",
            "action_type": "Consent Order",
            "action_date": "2022-08-15",
            "multi_state_action_id": "MS-2022-01",
            "docket_number": "DKT-99",
            "document_title": "Final Order",
            "document_url": "https://sml.texas.gov/orders/99.pdf",
        }
    ],
    "warnings": [],
}
```

- **Rationale**: Top-level keys (`company`, `names`, `licenses`, `regulatory_actions`) mirror `CompanyProfileAdminOut` / `api/models.py` directly. Nesting `regulator`, `resident_agent`, `trade_names`, and `status_history` inside each license avoids fabricating surrogate foreign keys (`company_license_id`, `regulator_id`, `resident_agent_id`) before a database exists, while keeping deduplication trivial during future ingestion.
- **Alternative considered**: Splitting `licenses` into `active_licenses` and `inactive_licenses`. Rejected because `CompanyLicense` stores a single table with `is_active: bool` and `CompanyRelatedRecordsOut` exposes a single `licenses` list.

### 2. Strictly Typed Helpers (`_int`, `_absolute_url`)

- Add a small `_int(text, label, warnings)` helper that strips commas and whitespace, parses integers with `int()`, and returns `None` with a warning on non-numeric values. Reuse it for `sponsored_mlos`, `active_branch_count`, `inactive_branch_count`, and `renewed_through`.
- Add a `_absolute_url(href)` helper using `urllib.parse.urljoin("https://www.nmlsconsumeraccess.org", href)` so relative links like `/EntityDetails.aspx/Branches/3030` normalize to absolute URLs, while `#`-only fragments return `None`. Reuse `_link()` safely so existing `INDIVIDUAL` behavior is unaffected.

### 3. Company Name Types and Trade Name Preservation

- Store the full raw summary `Other Trade Names` string (normalized whitespace, `None` if placeholder) verbatim in `company["trade_name"]` without truncating at 255 characters.
- Build `names` strictly with `OTHER_TRADE`, `PRIOR_OTHER_TRADE`, and `PRIOR_LEGAL` (matching `chk_company_name_type` in `migrations/004_company_nmls_details.sql`). Do **not** emit a `LEGAL` entry in `company_names` because `legal_name` lives on `company["legal_name"]`.
- Reuse `_split_name_list()` for semicolon-, newline-, or comma-delimited lists and deduplicate per `(name_type, name)`. Note: corporate suffixes like `Inc.` or `LLC` following a comma in a comma-delimited list should be preserved safely (extend suffix awareness in a company-specific wrapper or `_split_company_name_list()` without changing individual name parsing if needed).

### 4. Active and Inactive Company License Parsing

- Locate license sections by scanning for tables with `Regulator` / `License` headers or NMLS container headings indicating `Active` vs `Inactive` state licenses/registrations (`_company_licenses`).
- Determine `is_active`:
  - `False` when the enclosing section/heading indicates `inactive`, or the row itself carries an inactive indicator/class (e.g., `inactiveLicense` / `nonActive`).
  - `True` otherwise (active section default).
- Extract `nmls_license_record_id` as an integer from:
  1. Details row `id` matching `licenseDetails_(\d+)` (observed pattern from `extend-company-nmls-schema/design.md`),
  2. Link/element attributes referencing `licenseDetails_(\d+)` or `data-license-id`, or
  3. Warning if absent, setting `nmls_license_record_id` to `None`.
- Parse detail row contents into:
  - License scalar fields (`license_number`, `original_issue_date`, `license_status`, `status_date`, `renewed_through`).
  - `resident_agent`: match both `Resident Agent` and `Registered Agent` (including the known NMLS typo `Registred Agent` noted in `extend-company-nmls-schema/design.md`) and extract `company_name`, `agent_name`, `title`, `address`, `phone`, `fax`; return `None` when all fields are empty.
  - `trade_names`: extract license-level trade names listed under `Other Trade Names` / `Trade Name(s)` inside the details block, deduplicated while preserving order.
  - `status_history`: reuse `div.licenseStatusHst table.data` parsing, emitting only `start_date`, `end_date`, `end_status_label`, and `authorized_to_conduct_business` aligned with `CompanyLicenseStatusHistory`.

### 5. Branch Summary Extraction

- Search summary fields and branch summary headings/sections/links (e.g., `a[href*='/Branches/']`, text patterns matching `Active` / `Inactive` branch counts) to populate `active_branch_count`, `inactive_branch_count`, and `branches_url`.
- Keep all three `None` without warnings when no branch summary appears on the page.

### 6. Company Regulatory Actions Extraction

- Locate the company regulatory actions table via `_find_section_table(soup, ("regulatory action", "regulatory actions"))` (header-driven column matching).
- Map columns to `regulator_name`, `regulator_url`, `action_type`, `action_date`, `multi_state_action_id`, `docket_number`, `document_title`, and `document_url`, resolving relative URLs via `_absolute_url()`.
- When `company["has_regulatory_actions"]` is `True` and no rows are parsed, return `[]` and append `"Regulatory action details are not extracted"` to `warnings`. When `False`, return `[]` with no warning.

### 7. Summary Address and Multi-Line Normalization

- Company summary tables may render `Street Address`, `Mailing Address`, `Phone`, `Toll-Free Number`, `Fax`, `Website`, `Email`, `Sponsored MLOs`, `Fiscal Year End`, `Formed in`, `Date Formed`, `Stock Symbol`, `Business Structure`, and `Other Trade Names` / `Prior Other Trade Names` / `Prior Legal Names` with slight label variations (e.g., `Formed In` vs `Formed in`, `Toll Free` vs `Toll-Free Number`, `Business Structure/Type`). Match summary labels case-insensitively with normalized whitespace/punctuation.
- Use `<a>` `href` for `website` when present (falling back to normalized text) and strip `mailto:` prefix if present on `email` links? Wait: preserve visible email text (clean normalized string) rather than `mailto:` URL.

## Risks / Trade-offs

- **No saved live HTML fixtures for NMLS company pages** → Selectors are grounded in `scraping.py`'s existing NMLS Consumer Access conventions and the real-page observations documented in `openspec/changes/archive/2026-12-16-extend-company-nmls-schema/design.md` (`licenseDetails_<id>`, `Registred Agent`, `Present` / `Not Currently Authorized`, comma-separated trade names, `/EntityDetails.aspx/Branches/<id>`). Mitigation: isolate each section extractor into a focused helper, match labels case-insensitively, degrade gracefully with `warnings`, and verify against a real company page during or after implementation.
- **Comma-delimited corporate names containing `, Inc.` / `, LLC`** → Naive comma splitting would break `Acme, LLC` into two bogus entries. Mitigation: preserve common legal-entity designators (`inc`, `inc.`, `llc`, `l.l.c.`, `corp`, `corp.`, `ltd`, `ltd.`, `co`, `co.`, `lp`, `l.p.`, `llp`, `l.l.p.`, `n.a.`, `na`, `pc`, `p.c.`, `pllc`) when attached after a comma inside `_split_company_name_list()`.
- **Existing `test_company_page_keeps_minimal_stub` test in `test_scraping.py`** → Will break intentionally once `COMPANY` returns the structured record. Mitigation: update that test into comprehensive `CompanyEntityParsingTests` covering all sections and warning paths.
- **Shared helper regression risk for `INDIVIDUAL` parsing** → Reusing helpers in `scraping.py` must not change `INDIVIDUAL` outputs. Mitigation: keep company-specific helpers separate where semantics differ (e.g., `renewed_through` as `int`, company name types, company status history keys, company regulatory action columns) and run the full `test_scraping.py` suite.
