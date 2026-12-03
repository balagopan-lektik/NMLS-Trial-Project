# Proposal

## Why

Currently, `parse_entity_html()` in `scraping.py` only extracts basic metadata (`nmls_id`, `page_title`, and `table_count`). To make the scraper truly useful, we need to extract comprehensive details from all visible sections, tables, and fields rendered on the NMLS entity page and display them fully in the console.

## What Changes

- Expand `parse_entity_html()` to traverse all rendered tables, definition lists (`dl`/`dt`/`dd`), headers, and key-value sections from the BeautifulSoup parse tree.
- Extract structured records containing personal/company details, licensing information, and employment history tables.
- Print the comprehensive dictionary or JSON representation directly to the console in `main()`.

## Capabilities

### New Capabilities
- `comprehensive-entity-parsing`: Full-page data extraction covering all tables, sections, and fields on NMLS entity pages.

### Modified Capabilities
- `scraping-pipeline`: Updated parser logic to return granular field-level data rather than summary counts.

## Impact

- `scraping.py` parsing logic (`parse_entity_html()`).
- Console output formatting.
