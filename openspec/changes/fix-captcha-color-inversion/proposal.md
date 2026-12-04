# Proposal

## Why

The inspection of `processed_captcha.png` revealed that the image had an inverted black background with white text, causing EasyOCR to fail. We need to add color inversion (`ImageOps.invert`) to the preprocessing pipeline so that the text is dark on a clean white background.

## What Changes

- Import `ImageOps` from `PIL`.
- Update `preprocess_captcha_image()` to invert the grayscale image before upscaling and contrast enhancement.

## Capabilities

### New Capabilities
- `color-inverted-captcha-preprocessing`: Color inversion in preprocessing to yield standard dark text on white background for OCR.

### Modified Capabilities
- `softened-ocr-preprocessing`: Added color inversion step.

## Impact

- `scraping.py` preprocessing function (`preprocess_captcha_image`).
