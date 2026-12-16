# Design

## Context

See proposal.md. We are upgrading `parse_entity_html` from summary counts to full table and attribute extraction.

## Goals / Non-Goals

**Goals:**
- Extract all `table` structures into clean list-of-dict representations.
- Extract general text blocks, titles, and headings into a comprehensive record.
- Print the full record dictionary to the console.

**Non-Goals:**
- Database persistence or file export (deferred per user instruction).

## Decisions

### 1. BeautifulSoup Table Traversal
- **Decision:** Iterate over all `table` elements, extract headers (`th`) or use column indices, and extract rows (`tr` -> `td`).
- **Rationale:** Handles multi-column NMLS regulatory and employment tables cleanly.

### 2. Comprehensive Dictionary Structure
- **Decision:** Return a dictionary containing `nmls_id`, `page_title`, `tables` (list of parsed tables), and key attributes.
- **Rationale:** Provides all available page data in a clean, inspectable format.
