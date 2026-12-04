# Design

## Context

See proposal.md. Tesseract OCR is inaccurate on NMLS CAPTCHAs; switching to EasyOCR deep learning model.

## Goals / Non-Goals

**Goals:**
- Import `easyocr` and initialize a global or lazy reader instance (`easyocr.Reader(['en'])`).
- Replace `pytesseract` call with `reader.readtext(image_np, detail=0)`.
- Maintain all existing preprocessing, form filling, and gate enforcement logic.

**Non-Goals:**
- Commercial cloud APIs.

## Decisions

### 1. EasyOCR Reader Initialization
- **Decision:** Initialize `easyocr.Reader(['en'])` once or lazily when `solve_captcha()` runs.
- **Rationale:** Loads PyTorch model weights efficiently for inference.

### 2. Inference & Parsing
- **Decision:** Convert PIL image or numpy array into EasyOCR's expected input format, extract recognized text blocks, and join them into a clean string.
- **Rationale:** High accuracy on distorted alphanumeric web challenges.
