# Tasks

## 1. EasyOCR Migration

- [x] 1.1 Replace `pytesseract` with `easyocr` import and reader initialization in `scraping.py`. Verify by running Python syntax check (`python -m py_compile scraping.py`).
- [x] 1.2 Update `solve_captcha()` to use EasyOCR `readtext()` inference on the preprocessed image. Verify execution correctness.
