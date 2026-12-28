# Proposal

## Why

The standalone NMLS scraper currently obtains pages through a browser, while a separate Bright Data fetch wrapper is available. Integrating the wrapper is a first step toward eventually populating the application's database with scraped information.

## What Changes

- Fetch the configured NMLS entity URLs through `web_unlocker.py` and extract HTML from the returned response for the existing parser.
- Keep parsed records temporarily in memory and print them in the terminal.
- Report fetch errors, invalid responses, and pages that do not contain usable entity data rather than presenting them as successful records.
- Verify the actual Bright Data response format and whether the returned HTML contains the content currently available after browser section expansion.
- Defer database writes and frontend display.

## Capabilities

### New Capabilities

- `nmls-entity-fetching`: Fetch NMLS entity pages for parsing and terminal display, with explicit handling of unsuccessful or unusable responses.

### Modified Capabilities

None.

## Impact

- `scraping.py` and, if necessary, the response contract of `web_unlocker.py`.
- Bright Data API configuration and any dependencies needed to run the standalone scraper.
- Existing parsing and console output; database tables and the frontend remain unchanged.
