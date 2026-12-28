# Tasks

## 1. Shared submission flow

- [x] 1.1 Check the terms checkbox `ctl00_MainContent_cbxAgreeToTerms` in the shared CAPTCHA flow before submission; verify with focused tests for unchecked and already checked states using both OCR selections.
- [x] 1.2 Report an error and stop entity processing when a present checkbox cannot be checked; verify that no submission or parsing occurs in a focused test.
- [x] 1.3 Document that running the scraper checks the site's terms agreement and that users should review the terms first; verify the documentation matches the implemented behavior.

## 2. Verification

- [x] 2.1 Run the focused scraper tests and syntax check; verify the tests pass without changing OCR selection or parsing behavior.
