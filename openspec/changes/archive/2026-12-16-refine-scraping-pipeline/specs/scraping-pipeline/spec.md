# Spec Delta

## Purpose

Provides automated web scraping capabilities using Patchright and BeautifulSoup to extract and parse entity records reliably.

## ADDED Requirements

### Requirement: Browser-based Entity Rendering
The system SHALL launch an isolated browser instance via Patchright to load dynamic entity pages and render their full content.

#### Scenario: Successful page load
- **WHEN** the scraping runner navigates to a valid entity URL
- **THEN** the page waits until network idle state and renders DOM elements

### Requirement: Interactive Element Expansion
The system SHALL locate and click accordion triggers or dropdown buttons to reveal hidden structured data before extraction.

#### Scenario: Expanding dropdown sections
- **WHEN** hidden section triggers are detected on the page
- **THEN** the system clicks each visible trigger with appropriate pacing

### Requirement: HTML Parsing and Structuring
The system SHALL parse the rendered page content using BeautifulSoup to extract specific table structures and metadata into structured dictionaries.

#### Scenario: Parsing rendered entity HTML
- **WHEN** the page content is passed to the parser
- **THEN** a structured record containing the entity ID, title, and table count is returned

### Requirement: Robust Error Handling and Rate Limiting
The system SHALL handle navigation failures gracefully by capturing debug artifacts and enforcing randomized delays between requests.

#### Scenario: Handling navigation or CAPTCHA exceptions
- **WHEN** a navigation error or challenge gate occurs
- **THEN** the system logs the event, captures a debug screenshot, and continues execution safely
