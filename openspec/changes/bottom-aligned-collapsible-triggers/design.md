# Design

## Context

See `proposal.md` for motivation. Radix UI's `Collapsible.Root` connects `CollapsibleTrigger` and `CollapsibleContent` via React Context, so they can be ordered either trigger-first (for section headers like `Employment History` / `Regulatory Actions` / `Branch Summary`) or content-first (for "show more" entry details and `"View all"` lists).

## Goals / Non-Goals

**Goals:**
- Eliminate the vacant space between summary fields/cards and expanded fields/cards.
- Push the chevron trigger down to the bottom when expanded across all per-entry dropdowns (`RecordList`) and `"View all"` dropdowns (`PaginatedRecordList`, `LicenseSection`).

**Non-Goals:**
- Changing section-level card headers (`RecordDisclosure`, `RecordsDisclosure`, `Branch Summary`), which naturally keep their title trigger at the top of the card.

## Decisions

### 1. Remove default `mt-3` from `CollapsibleContent`
- **Decision**: Remove `"mt-3"` from `CollapsibleContent` in `frontend/src/components/ui/collapsible.jsx` and pass `className="mt-3"` explicitly on top-triggered section disclosures (`RecordDisclosure`, `RecordsDisclosure`, `Branch Summary`).
- **Content-first entry details (`RecordList`)**: Render `<Collapsible className="mt-2">` with `<CollapsibleContent className="mb-2">` before `<CollapsibleTrigger aria-label="More details" />`. The `mt-2` matches `DataFields`'s `gap-y-2`, so expanded detail rows flow with zero extra gap and push the chevron to the bottom.
- **Content-first `"View all"` lists (`PaginatedRecordList`, `LicenseSection`)**: Render `<Collapsible>` with `<CollapsibleContent className="mb-3">` before `<CollapsibleTrigger>`. `CardContent`'s `space-y-3` matches `RecordList`'s `gap-3`, so expanded cards flow seamlessly and push the `"View all"` trigger to the bottom.

## Risks / Trade-offs

- **Collapsed `<CollapsibleContent>` margin** → Radix sets `hidden` on closed `CollapsibleContent`, so `mb-2` / `mb-3` does not add height when collapsed.
