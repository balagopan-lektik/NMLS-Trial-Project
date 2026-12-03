# Design

## Context

See proposal.md. We are replacing manual `input()` pauses with local Tesseract OCR (`pytesseract` + Pillow) to achieve free, open-source automated CAPTCHA resolution.

## Goals / Non-Goals

**Goals:**
- Implement `solve_captcha(page)` using `pytesseract` and `Pillow`.
- Screenshot CAPTCHA DOM element bytes, convert via `io.BytesIO`, and run OCR.
- Automatically fill and submit the recognized text.

**Non-Goals:**
- Advanced image preprocessing (thresholding/noise removal) unless OCR accuracy on target challenges requires it.

## Decisions

### 1. In-Memory Image Processing with Pillow & PyTesseract
- **Decision:** Use `page.locator(...).screenshot()` to get raw bytes, load into `Image.open(BytesIO(img_bytes))`, and pass to `pytesseract.image_to_string()`.
- **Rationale:** Avoids unnecessary disk I/O while keeping dependencies minimal and open source.

### 2. Element Filling & Submission
- **Decision:** Use Patchright locators to locate the input field (`input[id*='captcha' i]`) and submit trigger (`button[type='submit'], input[type='submit']`), filling the OCR result and clicking.
- **Rationale:** Standard, reliable browser automation interaction.

## Risks / Trade-offs

- [OCR Accuracy on Distorted Text] → Mitigation: If target CAPTCHAs have heavy distortion, basic Tesseract may struggle; however, it fulfills the free/open-source requirement completely offline.
