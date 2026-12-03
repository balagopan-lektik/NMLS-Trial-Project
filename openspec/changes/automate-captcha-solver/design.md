# Design

## Context

See proposal.md for motivation. `scraping.py` currently pauses for manual typing (`input()`) upon CAPTCHA detection.

## Goals / Non-Goals

**Goals:**
- Design a modular `solve_captcha_automatically(page)` function that interfaces with a solver API client.
- Support image-to-text solver workflows (screenshotting challenge images and submitting bytes/base64).
- Automate form filling and submission clicks.

**Non-Goals:**
- Hardcoding specific paid solver API credentials directly into source control.

## Decisions

### 1. Modular Solver Hook
- **Decision:** Encapsulate solver logic in `solve_captcha(page)` with clear environment variable hooks (e.g., `SOLVER_API_KEY`).
- **Rationale:** Keeps the main scraping loop clean and allows easy swapping between OCR, LLM-based vision models, or commercial solvers (like 2Captcha).

### 2. Element Interaction via Patchright Locators
- **Decision:** Use Patchright locators to fill input fields (`page.locator("input[id*='captcha' i]").fill(solution)`) and click submit buttons (`page.locator("button[type='submit']").click()`).
- **Rationale:** Robust interaction mirroring real user behavior.

## Risks / Trade-offs

- [Incorrect Solver Output] → Mitigation: Check for error messages or failed validation banners after submission and retry or raise a structured exception.
- [API Rate Limits / Cost] → Mitigation: Cache or minimize unnecessary challenge triggers where session cookies persist.
