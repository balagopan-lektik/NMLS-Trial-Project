# Design

## Context

See `proposal.md` for motivation. Both `IndividualProfilePage` and `CompanyProfilePage` render `<LicenseSection licenses={...} />` from `frontend/src/components/profile/LicenseSection.jsx`, which slices `licenses` at index `5`.

## Goals / Non-Goals

**Goals:**
- Display the first 3 licenses by default and collapse the rest under `"View all licenses (N more)"` on both Individual and Company profile pages.
- Cover both Individual and Company license dropdowns in `frontend/test/pages.test.jsx`.

**Non-Goals:**
- Changing the backend response or adding pagination.

## Decisions

### 1. Lower `LicenseSection` threshold from `5` to `3`
- **Decision**: Define `DEFAULT_VISIBLE_LICENSES = 3` in `LicenseSection.jsx` and slice with `licenses.slice(0, DEFAULT_VISIBLE_LICENSES)` and `licenses.slice(DEFAULT_VISIBLE_LICENSES)`.
- **Alternative considered**: Collapsing all licenses behind a closed dropdown by default. Rejected because the user specifically requested showing 3 entries by default and revealing the rest on click.

## Risks / Trade-offs

- **Existing Individual profile test expects 5 visible + 1 hidden** → Update that assertion to `"View all licenses (3 more)"` and add a Company profile test with > 3 licenses.
