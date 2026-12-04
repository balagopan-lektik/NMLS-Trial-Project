# Tasks

## 1. Role-Aware Profile Data

- [x] 1.1 Update detail-route license queries to prioritize active/current records and then the most recent available dates; verify database tests cover ordering and preserve non-admin projections.

## 2. Profile Presentation

- [x] 2.1 Center and style both profile templates, omit missing fields and empty related sections, and add the employment and license disclosures; verify tests cover available-data rendering, first-five ordering, view-all behavior, and role restrictions.
- [x] 2.2 Show stored company branch counts and branches link when present, without a detailed location list; verify company-profile tests match the configured schema and omit unavailable details.
- [x] 2.3 Update README.md with the profile disclosure behavior, available company branch summary, and preserved role visibility; verify the documentation matches the implemented UI.

## 3. Integration Verification

- [x] 3.1 Run the full test suite and strict OpenSpec validation; verify all tests pass and the change validates without warnings.
