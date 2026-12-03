# Spec Delta

## Purpose

Enables comprehensive extraction of all tabular data, headers, and key-value attributes from rendered Nmls entity pages.

## ADDED Requirements

### Requirement: Granular Table Extraction
The system SHALL extract rows and columns from all rendered HTML data tables into structured list-of-dictionary objects.

#### Scenario: Parsing table headers and rows
- **WHEN** BeautifulSoup encounters table elements on the rendered page
- **THEN** it maps header cells and row cells into structured key-value pairs

### Requirement: Attribute and Heading Extraction
The system SHALL capture key-value pairs from display labels, definition lists, and section headings across the page.

#### Scenario: Capturing attribute pairs
- **WHEN** descriptive text or label-value blocks are processed
- **THEN** their keys and text values are included in the entity record

### Requirement: Comprehensive Console Output
The system SHALL output the full, detailed entity record dictionary directly to the console.

#### Scenario: Displaying scraped entity data
- **WHEN** entity parsing successfully completes
- **THEN** the entire dictionary containing all extracted tables and attributes is printed
