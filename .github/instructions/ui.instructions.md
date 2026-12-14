---
name: UI feature conventions
description: Conventions for storefront (ui) Gherkin feature files. Use when creating or editing files under features/ui/.
applyTo: "features/ui/**"
---
# CONV-UI v1.0: storefront feature files

Convention ID: `CONV-UI v1.0`. Load nonce: `nonce-ui-4c1e`.
Rule IDs (UI-xx) are checked by `.github/hooks/lint.py`. A lint failure is fed back to you after every write.

## UI-01 Location and name
`features/ui/<page-id>/<TICKET>-<kebab-slug>.feature`, where `<page-id>` is one of the page
ids in `shop/ui/pages/README.md`: `product-listing`, `product-detail`, `cart`,
`checkout`, `confirmation`. Use the page where the journey **starts**.
Example: `features/ui/product-listing/TKT-1-search-filters.feature`.

## UI-02 Header (first lines, exactly in this order)
```gherkin
# ticket: TKT-1
# run: <run id returned by start_run>
# conventions: CONV-UI v1.0
# nonce: <the load nonce of this file>
```

## UI-03 Feature tags
The line above `Feature:` is `@ui @<TICKET> @page:<page-id>`. `<page-id>` must equal the folder name.

## UI-04 User story
Directly under `Feature: <Page name>: <capability>` write the three narrative lines:
`As a shopper` / `I want ...` / `So that ...`.

## UI-05 Background navigates
A `Background:` is mandatory and its first step is `Given I am on the <page-id> page`.

## UI-06 First-person journeys
Every `When` step starts with `I ` (e.g. `When I select "Books" in the "Category" filter`).
Refer to elements by their **user-visible name** from the page spec, in double quotes.

## UI-07 Visible outcome
Every scenario has at least one `Then` step that asserts what the shopper **sees**, the
URL, or the page they are on (`Then I should see ...`, `Then the URL should contain ...`,
`Then I should be on the checkout page`).

## UI-08 Traceability
Every scenario carries an acceptance-criterion tag `@AC-<n>` (n = position in the ticket).
A scenario may carry several AC tags.

## UI-09 Forbidden in ui features
- HTTP vocabulary: status codes, `request`, `response`, `endpoint`, `GET/POST/PUT/PATCH/DELETE`.
- Database vocabulary: `table`, `row`, `SQL`, `column`.
- Implementation selectors: CSS ids/classes, `data-testid`, `xpath`.
- More than 8 steps in one scenario (split the journey instead).

## UI-10 Style
- Use a `Scenario Outline` with `Examples:` when only input values differ.
- "Does not reload" is phrased as observable behaviour:
  `Then the page should not have reloaded`.
- Ambiguous acceptance criteria get a `# TODO(clarify): AC-<n> <question>` comment above the scenario.
