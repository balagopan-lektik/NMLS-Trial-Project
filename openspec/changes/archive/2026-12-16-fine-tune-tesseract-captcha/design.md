# Design

## Context

See proposal.md. Tesseract returned unexpected characters because it lacked a strict character whitelist.

## Goals / Non-Goals

**Goals:**
- Add `tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789` to Tesseract config.
- Keep preprocessing clean and effective.

**Non-Goals:**
- Installing heavy deep-learning frameworks (EasyOCR) unless explicitly requested after whitelist testing.

## Decisions

### 1. Whitelist & PSM Configuration
- **Decision:** Pass `--psm 7 -c tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789` into `pytesseract.image_to_string()`.
- **Rationale:** Prevents Tesseract from guessing random punctuation or special symbols.
