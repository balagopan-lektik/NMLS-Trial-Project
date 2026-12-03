# Proposal

## Why

To achieve fully automated, free, and open-source scraping without external paid solver APIs or manual human intervention (`input()`), we need to integrate Tesseract OCR (`pytesseract` / Pillow) into `scraping.py` for local, offline CAPTCHA text recognition.

## What Changes

- Replace the manual `input()` prompt in `solve_captcha()` with local Tesseract OCR processing (`pytesseract` and Pillow).
- Capture screenshot bytes of the CAPTCHA element, load them with PIL, and extract the text string via `pytesseract.image_to_string()`.
- Automatically fill the extracted OCR text into the CAPTCHA form input field and trigger submission.
- Verify challenge clearance before proceeding with accordion expansion and data parsing.

## Capabilities

### New Capabilities
- `tesseract-captcha-solver`: Local offline OCR-based CAPTCHA resolution using Tesseract.

### Modified Capabilities
- `scraping-pipeline`: Updated to utilize local OCR for automated challenge bypassing.

## Impact

- `scraping.py` dependencies (requires `pytesseract` and `Pillow`).
- Local execution environment requires Tesseract binary installed.
