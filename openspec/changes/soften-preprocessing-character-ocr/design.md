# Design

## Context

See proposal.md. Hard binarization fused overlapping CAPTCHA letters, causing EasyOCR failures.

## Goals / Non-Goals

**Goals:**
- Remove `.point(lambda p: ...)` thresholding from `preprocess_captcha_image()`.
- Add `paragraph=False` and contrast adjustment parameters to EasyOCR `readtext()`.

**Non-Goals:**
- Complex morphological dilation/erosion filtering.

## Decisions

### 1. Grayscale-Only Enhancement
- **Decision:** `preprocess_captcha_image()` will upscale 3x and apply `ImageEnhance.Contrast`, returning the enhanced grayscale PIL image directly.
- **Rationale:** Preserves anti-aliased character boundaries for neural network feature extraction.

### 2. EasyOCR Token-Level Configuration
- **Decision:** Pass `paragraph=False` and contrast tuning flags into `READER.readtext()`.
- **Rationale:** Prevents paragraph grouping and improves recognition on tight character clusters.
