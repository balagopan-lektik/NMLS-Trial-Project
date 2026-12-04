# Design

## Context

See proposal.md. Raw OCR failed on distorted CAPTCHA images, and the script proceeded to scrape the gate page when bypass failed.

## Goals / Non-Goals

**Goals:**
- Implement PIL-based image preprocessing (grayscale `convert("L")`, resizing/upscaling `resize()`, point thresholding).
- Enforce strict flow control in `process_entity()`: return `None` if `solve_captcha()` returns `False`.

**Non-Goals:**
- Complex external ML models for image cleaning.

## Decisions

### 1. PIL Image Pipeline (`preprocess_captcha_image`)
- **Decision:** Convert image to grayscale (`L`), scale up 2x-3x using LANCZOS resampling, and apply a pointwise threshold table to increase text contrast.
- **Rationale:** Significantly improves Tesseract OCR accuracy on noisy/distorted web CAPTCHAs.

### 2. Strict Gate Interception in `process_entity`
- **Decision:** Check the return value of `solve_captcha(page)`. If it returns `False` (meaning CAPTCHA is still visible), immediately log an error, take a debug screenshot, and return `None`.
- **Rationale:** Prevents polluting datasets with terms-of-use gate pages.
