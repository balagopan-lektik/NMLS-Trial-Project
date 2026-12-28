# Proposal

## Why

The existing EasyOCR-based scraper does not reliably recognize the CAPTCHA.
Use ddddocr instead while keeping it easy to switch back to EasyOCR or add
another recognition technique later.

## What Changes

- Select the OCR technique with a variable at the top of `scraping.py`,
  defaulting to ddddocr.
- Retain EasyOCR as an alternative and give recognizers a consistent interface
  for image bytes and recognized text.
- Share the existing browser capture, submission, and challenge-checking flow.
- Report configuration and recognition failures without submitting an empty
  answer or proceeding as if a challenge were cleared.

## Capabilities

### New Capabilities
- `automated-captcha-solver`: Selectable image recognition and browser-based
  CAPTCHA submission with explicit failure handling.

### Modified Capabilities

None.

## Impact

- `scraping.py`, its standalone dependencies, and directly related usage
  documentation and tests.
- Browser-based entity scraping remains in place. Web Unlocker integration,
  database changes, and OCR accuracy comparisons are outside this change.
