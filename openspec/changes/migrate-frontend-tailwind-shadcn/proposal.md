# Proposal

## Why

The frontend currently uses hand-written CSS classes in `frontend/src/styles.css` and native `<button>`, `<input>`, `<label>`, and `<details>` elements across its layout, auth, directory, and profile components. Migrating to **Tailwind CSS** and **shadcn/ui** replaces custom stylesheet maintenance with utility classes and accessible, composable UI primitives.

## What Changes

- Install Tailwind CSS v4 (`tailwindcss`, `@tailwindcss/vite`) and shadcn/ui runtime dependencies (`clsx`, `tailwind-merge`, `class-variance-authority`, `lucide-react`, `@radix-ui/react-label`, `@radix-ui/react-collapsible`, `@radix-ui/react-slot`).
- Configure `@/*` path aliasing in `frontend/jsconfig.json` and `frontend/vite.config.js`, plus `frontend/components.json` (`tsx: false`).
- Replace custom CSS in `frontend/src/styles.css` with Tailwind v4 `@import "tailwindcss";` and shadcn/ui theme tokens.
- Add shadcn/ui primitives under `frontend/src/components/ui/` (`button.jsx`, `input.jsx`, `label.jsx`, `card.jsx`, `alert.jsx`, `badge.jsx`, `collapsible.jsx`) and `frontend/src/lib/utils.js` (`cn`).
- Update `PageShell.jsx`, `components/profile/*`, and `pages/*` to use Tailwind utilities and shadcn/ui components (including `<Collapsible>` for disclosures).
- Update disclosure assertions in `frontend/test/pages.test.jsx` from `.closest("details")` / `.open` to `aria-expanded` / content visibility.

## Capabilities

### New Capabilities
<!-- None: UI styling/component-library migration with no new functional requirements (`skip_specs: true` in .openspec.yaml). -->

### Modified Capabilities
<!-- None: no requirement changes. -->

## Impact

- **Dependencies**: `frontend/package.json` (`tailwindcss`, `@tailwindcss/vite`, `clsx`, `tailwind-merge`, `class-variance-authority`, `lucide-react`, `@radix-ui/react-*`).
- **Config**: `frontend/vite.config.js`, `frontend/jsconfig.json`, `frontend/components.json`.
- **Source**: `frontend/src/styles.css`, `frontend/src/lib/utils.js`, `frontend/src/components/ui/*`, `frontend/src/components/PageShell.jsx`, `frontend/src/components/profile/*`, `frontend/src/pages/*`.
- **Tests**: `frontend/test/pages.test.jsx` (disclosure assertions).
