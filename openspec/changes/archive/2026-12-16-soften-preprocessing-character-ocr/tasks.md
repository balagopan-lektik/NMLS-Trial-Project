# Tasks

## 1. Preprocessing & Inference Refinement

- [x] 1.1 Remove binarization thresholding from `preprocess_captcha_image()` in `scraping.py`. Verify via Python syntax check (`python -m py_compile scraping.py`).
- [x] 1.2 Update EasyOCR `readtext()` call with `paragraph=False` and character-level options. Verify execution correctness.
