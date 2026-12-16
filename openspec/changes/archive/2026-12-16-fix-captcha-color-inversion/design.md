# Design

## Context

See proposal.md. Processed CAPTCHA images had black backgrounds with white text; EasyOCR requires dark text on white.

## Goals / Non-Goals

**Goals:**
- Add `ImageOps.invert` to `preprocess_captcha_image()`.

**Non-Goals:**
- External API calls.

## Decisions

### 1. Inversion Step Placement
- **Decision:** Place `ImageOps.invert()` immediately after converting the PIL image to grayscale (`'L'`).
- **Rationale:** Flips pixel values reliably before resizing and contrast enhancement.
