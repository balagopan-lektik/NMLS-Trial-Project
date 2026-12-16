# Proposal

## Why

Currently, `parse_entity_html()` in `scraping.py` only captures basic metadata (`nmls_id`, `page_title`, and `table_count`). To maximize the utility of our scraping run, we need to extract all available structured text, labels, and table contents from the entity page and print the full comprehensive record directly to the console.

## What Changes

- Expand `parse_entity_html()` to traverse all rendered data tables, definition lists, headings, and key-value attributes.
- Return a granular, structured dictionary containing all scraped fields and tables.
- Print the comprehensive dictionary to the console during execution.

## Capabilities

### New Capabilities
- `comprehensive-entity-parsing`: Full-page data extraction covering tables, attributes, and sections on NMLS entity pages.

### Modified Capabilities
- `scraping-pipeline`: Updated parser output structure from summary metadata to full field-level data dictionaries.

## Impact

- `scraping.py` parsing logic and console output format.
