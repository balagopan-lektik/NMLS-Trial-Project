# Tasks

## 1. Role-aware entity directory

- [ ] 1.1 Add protected individual and company list queries/routes using the role matrix; verify each role sees only its permitted categories and each list includes all matching records.
- [ ] 1.2 Add directory views showing primary names and NMLS IDs, and document the role/list behavior in README.md; verify list rows and documentation match the specification.

## 2. Role-aware entity details

- [ ] 2.1 Add individual and company detail routes with fixed non-admin field projections; verify general and category-specific roles receive exactly the specified basic fields and cannot open the other entity type.
- [ ] 2.2 Add admin detail retrieval and views for all stored fields and related records; verify admin detail tests cover both entity types and their related data.

## 3. Integrated validation

- [ ] 3.1 Run the full test suite and `openspec validate "role-based-entity-browsing" --strict`; verify both complete successfully.
