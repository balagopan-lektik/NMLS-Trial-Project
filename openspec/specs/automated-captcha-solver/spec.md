# automated-captcha-solver Specification

## Purpose

Supports selectable image CAPTCHA recognition in the browser-based entity
scraper while preserving explicit handling of unsuccessful challenges.

## Requirements

### Requirement: Selectable CAPTCHA recognition
The scraper SHALL select an image recognition technique using a variable at the top of the script, defaulting to ddddocr and supporting EasyOCR as an alternative.

#### Scenario: Default recognition technique
- **WHEN** the scraper is run with its default selection
- **THEN** it uses ddddocr for CAPTCHA recognition

#### Scenario: Switch recognition technique
- **WHEN** the user changes the selection to EasyOCR
- **THEN** the scraper uses EasyOCR for CAPTCHA recognition

#### Scenario: Unsupported selection
- **WHEN** the selected technique is not supported
- **THEN** the scraper reports the configuration error without attempting CAPTCHA submission

### Requirement: CAPTCHA image recognition
The selected recognizer SHALL receive the captured CAPTCHA image and return recognized text to the shared submission flow.

#### Scenario: Recognize a captured image
- **WHEN** a visible image CAPTCHA is captured and the selected recognizer returns text
- **THEN** the shared submission flow receives that text

#### Scenario: Recognition fails
- **WHEN** the recognizer fails to initialize, raises an error, or returns empty text
- **THEN** the scraper reports failure and does not submit an answer or process the gated entity

### Requirement: Form submission and challenge verification
The scraper SHALL submit a nonempty recognized answer through the CAPTCHA form and check that the challenge is no longer visible before processing the entity.

#### Scenario: Challenge remains visible
- **WHEN** the challenge remains visible after submission
- **THEN** the scraper reports failure and does not process the gated entity

#### Scenario: Required form control is unavailable
- **WHEN** the CAPTCHA input or submit control is missing or not visible
- **THEN** the scraper reports failure and does not process the gated entity

#### Scenario: Challenge is no longer visible
- **WHEN** the answer is submitted and the challenge is no longer visible
- **THEN** the scraper may continue to the existing entity processing flow
