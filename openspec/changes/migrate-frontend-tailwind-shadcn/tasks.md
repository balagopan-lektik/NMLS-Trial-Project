# Tasks

## 1. Tailwind & shadcn/ui Toolchain Setup

- [x] 1.1 Install Tailwind CSS v4 (`tailwindcss`, `@tailwindcss/vite`) and shadcn/ui dependencies (`clsx`, `tailwind-merge`, `class-variance-authority`, `lucide-react`, `@radix-ui/react-label`, `@radix-ui/react-collapsible`, `@radix-ui/react-slot`) in `frontend/package.json` and verify `npm ls` succeeds.
- [x] 1.2 Configure `@/*` alias in `frontend/jsconfig.json` and `frontend/vite.config.js` (with `tailwindcss()` plugin), add `frontend/components.json` (`tsx: false`), and update `frontend/src/styles.css` with `@import "tailwindcss";` and shadcn theme tokens; verify `npm run build` succeeds.

## 2. shadcn/ui Primitives

- [x] 2.1 Create `frontend/src/lib/utils.js` (`cn`) and shadcn/ui primitives under `frontend/src/components/ui/` (`button.jsx`, `input.jsx`, `label.jsx`, `card.jsx`, `alert.jsx`, `badge.jsx`, `collapsible.jsx`); verify `npm run lint` passes.

## 3. Component & Page Migration

- [x] 3.1 Migrate `PageShell.jsx`, `LoginPage.jsx`, `RegisterPage.jsx`, `DirectoryPage.jsx`, and `NotFoundPage.jsx` to Tailwind utilities and shadcn `Card`, `Button`, `Input`, `Label`, `Alert`, and `Badge`.
- [x] 3.2 Migrate `components/profile/*`, `IndividualProfilePage.jsx`, and `CompanyProfilePage.jsx` to Tailwind grid/spacing utilities and shadcn `Card`, `Button`, `Alert`, `Badge`, and `Collapsible` (replacing `<details>/<summary>`).
- [x] 3.3 Update disclosure assertions in `frontend/test/pages.test.jsx` from `.closest("details")` / `.open` to `aria-expanded` / content visibility and verify `npx vitest run test/pages.test.jsx` passes.

## 4. End-to-End Frontend Verification

- [x] 4.1 Run `npm run lint`, `npm test`, and `npm run build` in `frontend/` and verify all checks pass with zero errors.
