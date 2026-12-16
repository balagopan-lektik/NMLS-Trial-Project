# Spec Delta

## Purpose

Enables local, offline, and free CAPTCHA resolution using Tesseract OCR integrated directly into the Patchright scraping workflow.

## ADDED Requirements

### Requirement: Local OCR Image Extraction
The system SHALL capture screenshot bytes of the CAPTCHA DOM element, load them into an in-memory PIL image, and run Tesseract OCR to extract the recognized text.

#### Scenario: Recognizing CAPTCHA text via Tesseract
- **WHEN** an image CAPTCHA element is located and visible on the page
- **THEN** the system screenshots the element, processes it with `pytesseract`, and returns the stripped text string

### Requirement: Automated Form Interaction
The system SHALL automatically populate the CAPTCHA text input field with the OCR result and click the form submission button.

#### Scenario: Filling and submitting OCR result
- **WHEN** Tesseract extracts the text string
- **THEN** the system fills the CAPTCHA input field and triggers form submission

### Requirement: Bypass Verification
The system SHALL verify that the CAPTCHA challenge element is no longer visible after form submission before continuing data scraping.

#### Scenario: Confirming challenge resolution
- **WHEN** the form is submitted with the OCR text
- **THEN** the system waits for network idle and ensures the CAPTCHA challenge gate has cleared
