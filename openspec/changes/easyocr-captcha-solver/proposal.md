# Proposal

## Why

Tesseract OCR continues to struggle with NMLS CAPTCHA distortions even with whitelisting and preprocessing. To achieve reliable, automated, free, and open-source CAPTCHA resolution, we will integrate EasyOCR—a deep learning OCR library built on PyTorch that excels at handling curved, noisy, and distorted text.

## What Changes

- Add `easyocr` dependency and initialize an EasyOCR reader instance for alphanumeric recognition.
- Replace `pytesseract.image_to_string()` in `solve_captcha()` with EasyOCR inference (`reader.readtext()`).
- Maintain image preprocessing, form filling, submission, and strict gate enforcement.

## Capabilities

### New Capabilities
- `easyocr-captcha-resolution`: Deep learning-based CAPTCHA text extraction using EasyOCR.

### Modified Capabilities
- `tesseract-captcha-solver`: Replaced by EasyOCR engine.

## Impact

- `scraping.py` OCR engine and dependency manifest.
