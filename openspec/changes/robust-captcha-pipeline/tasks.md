# Tasks

## 1. Preprocessing & Gate Enforcement

- [x] 1.1 Implement PIL image preprocessing (`grayscale`, `upscaling`, `thresholding`) in `scraping.py` before `pytesseract.image_to_string()`. Verify by running Python syntax check (`python -m py_compile scraping.py`).
- [x] 1.2 Update `process_entity()` to strictly abort scraping if `solve_captcha()` fails to clear the challenge. Verify gate enforcement logic.
