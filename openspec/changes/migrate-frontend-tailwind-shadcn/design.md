# Design

## Context

See `proposal.md` for motivation. The frontend is a Vite 8 + React 19 plain JavaScript project (`frontend/src/`), recently split into `pages/`, `components/`, `hooks/`, and `utils/`, styled by `frontend/src/styles.css`.

## Goals / Non-Goals

**Goals:**
- Configure Tailwind CSS v4 with `@tailwindcss/vite` and shadcn/ui for plain JS (`tsx: false`).
- Introduce reusable shadcn/ui primitives (`Button`, `Input`, `Label`, `Card`, `Alert`, `Badge`, `Collapsible`) under `frontend/src/components/ui/`.
- Migrate all layout, auth, directory, and profile components to Tailwind utilities and shadcn/ui primitives while preserving existing accessibility roles (`role="alert"`, `role="status"`, headings, labels) and visual hierarchy.

**Non-Goals:**
- Migrating to TypeScript.
- Changing backend APIs, routes, TanStack Query/Axios logic, or test data/flows.

## Decisions

### 1. Tailwind CSS v4 + plain-JS shadcn/ui setup
- **Decision**: Use `@tailwindcss/vite` plugin in `frontend/vite.config.js` alongside `resolve.alias` (`"@" -> "./src"`), `frontend/jsconfig.json`, and `frontend/components.json` (`tsx: false`).
- **Theme**: Keep the existing Lektik brand palette (`#152b3c` primary navy, `#245b83` accent blue, `#e8ecef` page background) mapped into shadcn CSS variables in `frontend/src/styles.css` so the app retains its visual identity while gaining shadcn's design tokens.

### 2. Core shadcn/ui component set
- `src/lib/utils.js`: `cn(...inputs)` via `clsx` + `tailwind-merge`.
- `src/components/ui/button.jsx`: `Button` (`cva` variants + `@radix-ui/react-slot`).
- `src/components/ui/input.jsx`: `Input`.
- `src/components/ui/label.jsx`: `Label` (`@radix-ui/react-label`).
- `src/components/ui/card.jsx`: `Card`, `CardHeader`, `CardTitle`, `CardContent`.
- `src/components/ui/alert.jsx`: `Alert`, `AlertDescription` (preserving `role="alert"` for errors and supporting status banners).
- `src/components/ui/badge.jsx`: `Badge` (for user role and entity NMLS IDs).
- `src/components/ui/collapsible.jsx`: `Collapsible`, `CollapsibleTrigger`, `CollapsibleContent` (`@radix-ui/react-collapsible`).

### 3. Replacing `<details>/<summary>` with `<Collapsible>` (Option A)
- **Decision**: Replace `<details className="... profile-disclosure">` in `RecordDisclosure`, `RecordsDisclosure`, `LicenseSection`, and `CompanyProfilePage` (Branch Summary) with `<Collapsible>` + `<CollapsibleTrigger>` + `<CollapsibleContent>`.
- **Test impact**: Update `frontend/test/pages.test.jsx` disclosure assertions from `.closest("details")` / `.open` to checking `aria-expanded` on the trigger button and visibility of the disclosed content.
- **Alternative considered**: Keeping native `<details>/<summary>` with Tailwind classes. Rejected per user preference for consistent shadcn/ui `<Collapsible>` components.

## Risks / Trade-offs

- **Radix Collapsible unmounts or hides closed content** → `CollapsibleContent` hides content when closed (`hidden` attribute / unmounted), so `pages.test.jsx` should assert `screen.queryByText(...)` is `null` before click and present after click, plus `aria-expanded` on the trigger.
- **`oxlint` compatibility with shadcn JSX** → Run `npm run lint` after adding `components/ui/*` to ensure zero lint issues.
