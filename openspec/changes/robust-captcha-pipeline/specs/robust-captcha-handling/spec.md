# Spec Delta

## Purpose

Ensures high-accuracy OCR via image preprocessing and prevents scraping gateway/challenge pages when CAPTCHA clearance fails.

## ADDED Requirements

### Requirement: Advanced Image Preprocessing for OCR
The system SHALL convert CAPTCHA screenshot images to grayscale, upscale resolution, and apply thresholding before running Tesseract OCR.

#### Scenario: Preprocessing distorted CAPTCHA
- **WHEN** raw screenshot bytes are captured from the CAPTCHA element
- **THEN** the PIL image is converted to grayscale, resized/upscaled, and binarized to maximize OCR recognition

### Requirement: Strict Gate Execution Enforcement
The system SHALL abort entity scraping if the CAPTCHA challenge cannot be successfully bypassed, preventing scraping of gateway or terms-of-use pages.

#### Scenario: Halting scraping on CAPTCHA failure
- **WHEN** `solve_captcha()` fails to clear the challenge element
- **THEN** entity processing is aborted and no parse attempt is made on the gate page
