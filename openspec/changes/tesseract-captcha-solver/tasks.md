# Tasks

## 1. Tesseract Integration

- [x] 1.1 Add `pytesseract` and Pillow integration in `solve_captcha()` within `scraping.py` to process CAPTCHA element screenshots. Verify by running Python syntax check (`python -m py_compile scraping.py`).
- [x] 1.2 Implement automatic filling of the OCR result into the CAPTCHA input field and trigger form submission. Verify interaction flow.

## 2. Verification

- [x] 2.1 Implement post-submission validation to check that the CAPTCHA element is no longer visible. Verify verification checks.
