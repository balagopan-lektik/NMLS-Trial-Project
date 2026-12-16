# Proposal

## Why

Our previous run revealed two critical gaps: (1) raw Tesseract extraction failed on the distorted CAPTCHA image, returning an empty string, and (2) the script proceeded to scrape the challenge/terms-of-use gate page instead of blocking or retrying when CAPTCHA clearance failed. We need image preprocessing (grayscale, upscaling, thresholding) and strict gate enforcement.

## What Changes

- Add image preprocessing (`.convert("L")`, resizing/upscaling, and binarization/thresholding) before running `pytesseract`.
- Enforce strict gate execution in `process_entity()`: if `solve_captcha()` fails to clear the CAPTCHA after retries/preprocessing, halt entity processing, take a debug screenshot, and skip scraping the target entity page.

## Capabilities

### New Capabilities
- `robust-captcha-handling`: Advanced image preprocessing for OCR and strict gate enforcement in scraping runners.

### Modified Capabilities
- `tesseract-captcha-solver`: Upgraded with preprocessing and failure-blocking logic.

## Impact

- `scraping.py` preprocessing and error-control flow.
