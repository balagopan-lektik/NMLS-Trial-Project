# Design

## Context

See `proposal.md` for motivation. `LicenseSection.jsx` currently delegates rendering to `RecordList`, which renders every non-empty key in each license object. Individual licenses use `license_type`, whereas Company licenses use `license_name` alongside `id`, `regulator_name`, and `license_status`.

## Goals / Non-Goals

**Goals:**
- Display only `id`, `regulator_name`, `license_type` (or `license_name` on companies), and `license_status` by default on each license card.
- Render any remaining non-empty license fields inside a per-license `<Collapsible>` `"More details"` dropdown.
- Preserve the existing 3-license default cutoff and `"View all licenses (N more)"` outer dropdown.

**Non-Goals:**
- Changing other `RecordList` consumers (`Other Names`, `Employment History`, `Regulatory Actions`, etc.).
- Modifying backend schemas or permissions.

## Decisions

### 1. Shared chevron-only entry dropdown via `RecordList` + `summaryFields`
- **Decision**:
  - Update `CollapsibleTrigger` in `frontend/src/components/ui/collapsible.jsx` to only render `<span>{children}</span>` when `children` is truthy and use `ml-auto` on `<ChevronDown />` so icon-only triggers align cleanly to the right.
  - Update `RecordList` in `frontend/src/components/profile/RecordSections.jsx` so per-entry detail triggers render `<CollapsibleTrigger aria-label="More details" />` with no visible text, applying uniformly to **Regulatory Actions**, **State Licenses and Registrations**, and any other `summaryFields` consumer.
  - Update `LicenseSection.jsx` to pass `summaryFields={["id", "regulator_name", "license_type", "license_name", "license_status"]}` to `RecordList`, avoiding duplicate card-rendering logic.

## Risks / Trade-offs

- **Icon-only trigger discoverability & accessibility** → `aria-label="More details"` keeps screen-reader and Testing Library `getByRole("button", { name: "More details" })` queries working without visible label text.
- **Existing tests in `pages.test.jsx` check `LICENSE-6` / `CO-LICENSE-3` / `CO-LICENSE-5` directly** → Update those assertions to check summary fields by default and expand the `"More details"` chevron button to verify `license_number`.
