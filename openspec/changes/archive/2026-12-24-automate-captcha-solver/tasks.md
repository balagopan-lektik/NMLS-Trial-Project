# Tasks

## 1. Selectable recognition

- [x] 1.1 Add a top-level OCR selection defaulting to ddddocr, initialize only the selected recognizer, and reject unknown selections; verify default, EasyOCR, and unsupported selections with focused tests.
- [x] 1.2 Adapt ddddocr and EasyOCR to accept captured image bytes and return text, preserving EasyOCR preprocessing; verify both adapters with focused tests and mocked model calls.
- [x] 1.3 Declare and document the standalone scraper dependencies and how to switch techniques; verify the documented setup and selection instructions.

## 2. Browser integration

- [x] 2.1 Connect the selected recognizer to the shared screenshot and submission flow without changing entity parsing; verify the captured bytes and selected result are passed through with focused tests.
- [x] 2.2 Report initialization, recognition, empty-output, and missing-control failures without submitting or processing the gated entity; verify each failure with focused tests.
- [x] 2.3 Preserve post-submission challenge checking and stop when the challenge remains visible; verify the failure and continuation paths with focused tests.

## 3. Integration verification

- [x] 3.1 Run the focused scraper tests and syntax check; optionally verify the selected technique on an authorized live challenge, reporting the observed result without assuming OCR accuracy.
