# Proposal

## Why

The CAPTCHA page includes a terms agreement checkbox that the scraper does not
currently check. The Continue control was observed disabled, preventing the
scraper from submitting the recognized answer.

## What Changes

- Check the page's terms agreement checkbox before submitting the CAPTCHA.
- Use the shared browser flow for both ddddocr and EasyOCR.
- Report a failure instead of submitting when the checkbox cannot be checked.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `automated-captcha-solver`: Include the terms checkbox in the shared
  pre-submission flow.

## Impact

- Standalone browser scraper and focused tests.
- Running the scraper will affirm the site's terms; users must review and agree
  to those terms before running it. OCR selection and entity parsing are unchanged.
