# Spec Delta

## Purpose

Establishes a professional relational PostgreSQL schema to store scraped NMLS individual and company profile data.

## ADDED Requirements

### Requirement: Normalized Individual and Company Tables
The system SHALL provide distinct tables for individuals and companies using NMLS ID as their primary key.

#### Scenario: Storing individual and company profiles
- **WHEN** scraped entity data is processed
- **THEN** individual records are stored in `individuals` and company records in `companies`

### Requirement: Employment Junction Table
The system SHALL provide an `employment_relationships` junction table connecting companies to individuals with status and date attributes.

#### Scenario: Linking employees to companies
- **WHEN** employment or authorized representative ties are scraped
- **THEN** records are inserted into `employment_relationships` linking company and individual NMLS IDs

### Requirement: License and Regulatory Action Tables
The system SHALL maintain normalized child tables for individual licenses and regulatory/disciplinary actions.

#### Scenario: Storing licenses and regulatory disclosures
- **WHEN** license tables or disciplinary notices are extracted
- **THEN** records are linked via foreign keys to the respective entity
