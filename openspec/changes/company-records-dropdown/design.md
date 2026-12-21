# Design

## Context

See `proposal.md` for motivation. `CompanyProfilePage.jsx` currently renders `Employment Relationships` with `<RecordsDisclosure>` and `License Trade Names` / `License Status History` with `<RecordsSection>`. `RecordsSection` in `frontend/src/components/profile/RecordSections.jsx` renders all visible records without a cap.

## Goals / Non-Goals

**Goals:**
- Show 3 entries by default and collapse additional entries under `"View all (N more)"` for `Employment Relationships`, `License Trade Names`, and `License Status History` on `CompanyProfilePage`.
- Keep `RecordsSection` backwards-compatible when `defaultVisible` is omitted.

**Non-Goals:**
- Changing `IndividualProfilePage` (`Other Names`, `Employment History`, `Regulatory Actions`).
- Modifying role permissions or backend endpoints.

## Decisions

### 1. Optional `defaultVisible` and `summaryFields` props in `RecordSections.jsx`
- **Decision**:
  - Add `summaryFields` (optional array of field keys) to `RecordList({ records, summaryFields })`. When provided, render only matching non-empty keys in the card's primary `<DataFields>` and place all remaining non-empty keys inside a `<Collapsible>` `"More details"` dropdown.
  - Extract a shared `PaginatedRecordList({ records, defaultVisible, summaryFields })` helper used by both `RecordsSection` and `RecordsDisclosure`. When `defaultVisible` is a positive number and `records.length > defaultVisible`, render `records.slice(0, defaultVisible)` above a `<Collapsible>` `"View all (N more)"` containing the rest.
  - On `CompanyProfilePage.jsx`, pass `defaultVisible={3}` and `summaryFields={["id", "company_id", "regulator_name"]}` to **Regulatory Actions** (`<RecordsDisclosure>`), and `defaultVisible={3}` to `Employment Relationships`, `License Trade Names`, and `License Status History` (`<RecordsSection>`).
- **Alternative considered**: Creating separate components for Company regulatory actions and Company record lists. Rejected because optional `defaultVisible` and `summaryFields` props keep `RecordSections.jsx` cohesive and reusable.

## Risks / Trade-offs

- **Multiple `"View all (N more)"` triggers on the same page** → In `pages.test.jsx`, test with distinct counts or `getAllByRole("button", { name: ... })` / scoped queries if multiple sections have the same overflow count.
