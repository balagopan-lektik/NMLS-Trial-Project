# Proposal

## Why

Aggressive binarization (thresholding) in `preprocess_captcha_image()` fuses overlapping characters into solid black blobs, causing EasyOCR to fail on CAPTCHA recognition. We need to soften the preprocessing pipeline by removing binarization, preserving smooth grayscale gradients, and tuning EasyOCR parameters for character-level alphanumeric recognition without dictionary assumptions.

## What Changes

- Modify `preprocess_captcha_image()` to return a smooth, enhanced grayscale image without hard thresholding.
- Update EasyOCR inference parameters (`paragraph=False`, contrast adjustments) to handle overlapping or connected alphanumeric characters effectively.

## Capabilities

### New Capabilities
- `softened-ocr-preprocessing`: Smooth grayscale and contrast-enhanced image preparation optimized for character-level neural OCR.

### Modified Capabilities
- `easyocr-captcha-resolution`: Adjusted preprocessing and inference parameters.

## Impact

- `scraping.py` image preprocessing and EasyOCR read call.
