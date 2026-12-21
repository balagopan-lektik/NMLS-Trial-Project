# Design

## Context

See `proposal.md` for motivation. `CompanyProfilePage` renders `<RecordsSection id="RegulatoryActions" records={actions} title="Regulatory Actions" />` and links to `#RegulatoryActions` from `BasicInformation`. `RecordsDisclosure` in `frontend/src/components/profile/RecordSections.jsx` uses shadcn `<Collapsible>` but does not currently accept an `id` prop.

## Goals / Non-Goals

**Goals:**
- Make **Regulatory Actions** on `CompanyProfilePage` a collapsible dropdown using `RecordsDisclosure`.
- Preserve `#RegulatoryActions` anchor navigation and `isAdmin` gating.

**Non-Goals:**
- Changing `IndividualProfilePage` or modifying role permissions.

## Decisions

### 1. Reuse `RecordsDisclosure` with optional `id`
- **Decision**: Add `id` to `RecordsDisclosure({ id, records, title })` (`<Card id={id}>`) and switch `CompanyProfilePage.jsx` from `<RecordsSection>` to `<RecordsDisclosure>` for `Regulatory Actions`.
- **Alternative considered**: Duplicating `<Collapsible>` inline in `CompanyProfilePage.jsx`. Rejected because `RecordsDisclosure` already encapsulates the empty-record filtering and `<Card>` + `<Collapsible>` markup.

## Risks / Trade-offs

- **Anchor link `#RegulatoryActions` jumps to collapsed card** → Preserving `id="RegulatoryActions"` on `<Card>` keeps anchor scrolling working; user can expand the dropdown right there.
