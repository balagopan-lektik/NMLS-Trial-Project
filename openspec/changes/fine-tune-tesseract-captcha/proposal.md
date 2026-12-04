# Proposal

## Why

Tesseract OCR recently misread a CAPTCHA because it lacked character whitelisting and optimal page segmentation mode (PSM) settings. Since NMLS CAPTCHAs are strictly alphanumeric, we can drastically improve accuracy by configuring Tesseract with an alphanumeric whitelist and optimized preprocessing, with EasyOCR queued as a fallback option if needed.

## What Changes

- Update `pytesseract.image_to_string()` configuration with `--psm 7` (single text line) and `-c tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789`.
- Refine `preprocess_captcha_image()` to produce cleaner binary images.
- Prepare an EasyOCR fallback mechanism if Tesseract confidence or validation fails.

## Capabilities

### New Capabilities
- `fine-tuned-tesseract`: Optimized Tesseract configuration with alphanumeric whitelisting and robust preprocessing.

### Modified Capabilities
- `robust-captcha-handling`: Upgraded OCR config parameters.

## Impact

- `scraping.py` OCR configuration and preprocessing pipeline.
