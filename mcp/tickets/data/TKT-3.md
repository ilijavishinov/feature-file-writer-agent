---
id: TKT-3
title: Order items quantity constraint
status: To Do
labels: [database, data-quality]
reporter: dba
---
## Description
`order_items.quantity` currently accepts any integer. It must be a positive integer.

## Acceptance criteria
1. Inserting or updating an `order_items` row with quantity ≤ 0 is rejected.
2. Existing rows are unaffected by the migration; the migration fails if any existing row would violate the constraint.
3. The constraint is reversible (down migration removes it).
