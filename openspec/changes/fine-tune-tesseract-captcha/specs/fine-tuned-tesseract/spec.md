# Spec Delta

## Purpose

Provides fine-tuned Tesseract OCR configuration specifically tailored for alphanumeric web CAPTCHAs.

## ADDED Requirements

### Requirement: Alphanumeric Character Whitelisting
The system SHALL configure Tesseract OCR to restrict recognized characters strictly to uppercase and lowercase letters and digits (`A-Z`, `a-z`, `0-9`).

#### Scenario: Restricting OCR output to alphanumeric
- **WHEN** Tesseract processes the preprocessed CAPTCHA image
- **THEN** it ignores punctuation and non-alphanumeric noise based on the whitelist config

### Requirement: Optimized Page Segmentation Mode
The system SHALL use PSM 7 (`--psm 7`) to treat the CAPTCHA image as a single text line.

#### Scenario: Single-line text segmentation
- **WHEN** Tesseract evaluates the image layout
- **THEN** it expects a single horizontal line of text
