# Design

## Context

See proposal.md. Currently `parse_entity_html` returns summary counts instead of field-level data.

## Goals / Non-Goals

**Goals:**
- Upgrade `parse_entity_html(html, nmls_id)` to extract all table contents and label-value pairs.
- Format the output as a rich, structured dictionary.
- Display the complete record in the console.

**Non-Goals:**
- Storing the data in PostgreSQL or JSON files (explicitly deferred per user instructions).

## Decisions

### 1. Robust Table & Row Parsing via BeautifulSoup
- **Decision:** Iterate over all `table` elements, extract `th` headers (or fallback column indices), and map `td` cells into list-of-dictionary structures.
- **Rationale:** Handles multi-column licensing and employment history tables reliably.

### 2. General Key-Value and Label Extraction
- **Decision:** Extract text from common container tags (like labels, spans, and form/display groups) alongside tables.
- **Rationale:** Ensures summary information (name, license status, etc.) isn't missed.
