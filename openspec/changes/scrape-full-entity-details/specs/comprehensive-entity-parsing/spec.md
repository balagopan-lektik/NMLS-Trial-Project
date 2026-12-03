# Spec Delta

## Purpose

Enables deep and comprehensive extraction of all structured text, key-value attributes, and tabular data from rendered NMLS entity pages.

## ADDED Requirements

### Requirement: Granular Tabular Data Extraction
The system SHALL extract rows and columns from all data tables rendered within the entity page following accordion expansion.

#### Scenario: Extracting table rows into structured dictionaries
- **WHEN** BeautifulSoup processes tables on the rendered page
- **THEN** header cells and row data are paired into structured key-value records

### Requirement: Section and Key-Value Attribute Extraction
The system SHALL extract all labels, headings, and corresponding values (such as license numbers, status, and address details) present on the page.

#### Scenario: Capturing attribute pairs
- **WHEN** metadata sections or definition lists are encountered
- **THEN** labels and values are extracted and added to the entity record dictionary

### Requirement: Comprehensive Console Display
The system SHALL output the full aggregated entity data record directly to the console output.

#### Scenario: Printing full scraped record
- **WHEN** parsing completes successfully for an entity ID
- **THEN** the entire dictionary containing all extracted fields is printed to the console
