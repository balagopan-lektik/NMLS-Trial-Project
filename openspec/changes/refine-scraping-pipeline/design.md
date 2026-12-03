# Design

## Context

Current implementation in `scraping.py` uses Patchright and BeautifulSoup in a linear script without comprehensive error boundaries, robust locator waiting, or request throttling. See proposal.md for motivation.

## Goals / Non-Goals

**Goals:**
- Refactor `scraping.py` into structured, robust functions with clean error handling and debug screenshot capture.
- Implement randomized request jitter to prevent aggressive rate-limiting.
- Ensure clean extraction of entity HTML and table metadata.

**Non-Goals:**
- Implementing fully automated CAPTCHA solving via third-party APIs (retained as manual/pause fallback).
- Integrating scraper data into PostgreSQL or Express backend in this phase.

## Decisions

### 1. Patchright + BeautifulSoup Hybrid Architecture
- **Decision:** Keep browser rendering with Patchright (`sync_api`) and parse static HTML via BeautifulSoup.
- **Rationale:** Gives us full control over dynamic DOM rendering (accordions, iframes) while keeping parsing lightweight and fast.
- **Alternatives Considered:** Pure requests (fails on dynamic JavaScript rendering) or full Playwright locator scraping (slower and more verbose for complex tables).

### 2. Error Boundaries & Debug Screenshots
- **Decision:** Wrap each target ID iteration in a `try/except` block that captures a timestamped or named screenshot upon failure.
- **Rationale:** Prevents batch termination on single-page timeouts and aids visual debugging when elements change.

### 3. Request Throttling (Jitter)
- **Decision:** Add randomized sleep intervals (`random.uniform(2.0, 5.0)`) between entity requests.
- **Rationale:** Reduces bot-detection signatures on target servers.

## Risks / Trade-offs

- [Site Structure Changes] → Mitigation: Use flexible CSS selectors and maintain clean selector constants in `scraping.py`.
- [Network Timeouts] → Mitigation: Add explicit `wait_for_selector` and timeout parameters instead of relying solely on `networkidle`.
