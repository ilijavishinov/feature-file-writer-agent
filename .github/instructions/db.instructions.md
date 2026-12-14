---
name: DB feature conventions
description: Conventions for database (db) Gherkin feature files. Use when creating or editing files under features/db/.
applyTo: "features/db/**"
---
# CONV-DB v1.0: data-integrity feature files

Convention ID: `CONV-DB v1.0`. Load nonce: `nonce-db-e58d`.
Rule IDs (DB-xx) are checked by `.github/hooks/lint.py`. A lint failure is fed back to you after every write.

## DB-01 Location and name
`features/db/<table>/<TICKET>-<kebab-slug>.feature`. `<table>` is one of `products`,
`carts`, `orders`, `order_items` (see `shop/db/schema.md`).
Example: `features/db/order_items/TKT-3-quantity-positive.feature`.

## DB-02 Header (first lines, exactly in this order)
```gherkin
# ticket: TKT-3
# run: <run id returned by start_run>
# conventions: CONV-DB v1.0
# nonce: <the load nonce of this file>
```

## DB-03 Feature tags
The line above `Feature:` is `@db @<TICKET> @table:<table>`, with `@migration` appended when
the ticket changes the schema (constraint, index, column).

## DB-04 Background pins the schema version
A `Background:` is mandatory. Its first step is
`Given the test database is migrated to version "<NNNN>"` (use the current version from
`shop/db/schema.md`, or the new version the migration introduces).

## DB-05 Every scenario cleans up (mandatory)
The **last step of every scenario** is exactly:
`And the test data created by this scenario is removed`

## DB-06 Name the constraint / index
Scenarios about a constraint or index name it explicitly: `constraint "<name>"` or `index "<name>"`.
Naming pattern: `<table>_<column>_<rule>` (e.g. `order_items_quantity_positive`, `orders_customer_id_idx`).

## DB-07 Migrations are tested in both directions
A file tagged `@migration` contains at least three scenarios tagged:
- `@up`: the migration applies and the constraint/index exists afterwards;
- `@down`: the down migration removes it again;
- `@existing-data`: behaviour with pre-existing rows (kept intact, or the migration fails and rolls back).

## DB-08 Boundaries
Rejection rules are shown with boundary values in a `Scenario Outline` (`Examples:` with
`value` and `outcome` columns, e.g. 0, -1 rejected and 1 accepted).

## DB-09 Traceability
Every scenario carries `@AC-<n>` tags (n = position in the ticket).

## DB-10 Forbidden in db features
- Touching data the test did not create: `delete all`, `truncate`, `DELETE FROM` without a
  test-data qualifier, "stale", "existing carts". **Tests never clean production-like data.**
- HTTP vocabulary (status codes, `request`, `response`, `endpoint`) and UI vocabulary (`click`, `page`).
- Timing thresholds in ms. Performance in db is expressed as index existence or query-plan steps
  (`Then the query plan for "<query>" uses index "<name>"`), tagged `@performance`.
- Ambiguous acceptance criteria get a `# TODO(clarify): AC-<n> <question>` comment above the scenario.
