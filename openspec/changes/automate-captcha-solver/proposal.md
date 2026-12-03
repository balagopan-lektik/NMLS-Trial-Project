# Proposal

## Why

Currently, `scraping.py` pauses for manual intervention (`input(...)`) whenever a CAPTCHA or gate is detected. Automating this step via an external solver API (or image/token solver hook) allows uninterrupted, fully automated scraping batches.

## What Changes

- Replace the manual `input()` prompt in `solve_captcha()` with an automated solver API client integration (e.g., 2Captcha, CapSolver, or OCR/Vision model).
- Automatically fill the solved CAPTCHA solution into the input field and trigger form submission.
- Verify whether the CAPTCHA challenge was successfully bypassed before proceeding to accordion expansion and parsing.

## Capabilities

### New Capabilities
- `automated-captcha-solver`: Integration with third-party or model-based CAPTCHA resolution services within the scraping loop.

### Modified Capabilities
- `scraping-pipeline`: Updated to handle automated solver responses instead of human input pauses.

## Impact

- `scraping.py` execution flow (removes blocking `input()` calls).
- Introduction of environment variables or API keys for solver services.
