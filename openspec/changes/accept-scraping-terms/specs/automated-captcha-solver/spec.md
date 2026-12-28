# Spec Delta

## ADDED Requirements

### Requirement: Terms agreement before submission
When the CAPTCHA page displays the terms agreement checkbox, the scraper SHALL check it before submitting a recognized answer, regardless of the selected OCR technique.

#### Scenario: Unchecked terms checkbox
- **WHEN** a recognized answer is ready and the terms checkbox is unchecked
- **THEN** the scraper checks the checkbox before submitting the answer

#### Scenario: Already checked terms checkbox
- **WHEN** a recognized answer is ready and the terms checkbox is already checked
- **THEN** the scraper leaves it checked before submitting the answer

#### Scenario: Checkbox cannot be checked
- **WHEN** the terms checkbox is present but cannot be checked
- **THEN** the scraper reports failure without submitting the answer or processing the gated entity
