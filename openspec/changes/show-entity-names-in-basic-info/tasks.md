# Tasks

## 1. Entity Name Visibility

- [x] 1.1 Add only the individual name components and company legal name to the existing non-admin detail projections, render a labeled Name field in both Basic Information layouts for every authorized role, and update focused route tests for full/partial/missing names; verify other restricted fields remain hidden and category-denial tests still pass.
- [x] 1.2 Update the README role and profile descriptions to explain that names appear in Basic Information for all authorized viewers while other fields remain role-restricted; verify the documentation matches the implemented behavior.

## 2. Integration Verification

- [x] 2.1 Run the full test suite and strict OpenSpec validation for `show-entity-names-in-basic-info`; verify all tests pass and validation reports no warnings.
