---
name: API feature conventions
description: Conventions for REST API (api) Gherkin feature files. Use when creating or editing files under features/api/.
applyTo: "features/api/**"
---
# CONV-API v1.0: REST API feature files

Convention ID: `CONV-API v1.0`. Load nonce: `nonce-api-9b27`.
Rule IDs (API-xx) are checked by `.github/hooks/lint.py`. A lint failure is fed back to you after every write.

## API-01 Location and name: one file per endpoint
`features/api/<resource>/<method>-<path-slug>.feature`. `<resource>` is one of `products`,
`cart`, `orders`. `<path-slug>` is the path without the resource, with `{id}` written as `id`.
Examples: `GET /cart/{id}/total` → `features/api/cart/get-id-total.feature`,
`GET /orders` → `features/api/orders/get-collection.feature`.
If the file already exists, **add** scenarios to it instead of creating a second file.

## API-02 Header (first lines, exactly in this order)
```gherkin
# ticket: TKT-2
# run: <run id returned by start_run>
# conventions: CONV-API v1.0
# nonce: <the load nonce of this file>
```
If you extend an existing file, add your ticket to the `# ticket:` line (comma separated).

## API-03 Feature tags
The line above `Feature:` is `@api @<TICKET> @endpoint:<METHOD>:<path>`, e.g.
`@api @TKT-2 @endpoint:GET:/cart/{id}/total`.

## API-04 Feature title
`Feature: <METHOD> <path>`, followed by one line describing the purpose.

## API-05 Background
A `Background:` is mandatory and contains `Given the API base URL is "https://api.shop.test/v1"`.

## API-06 Request/response language
- Every `When` step is `When the client sends <METHOD> "<path>"` (optionally `with body:` + docstring, or `with query "<k>=<v>"`).
- Every scenario has `Then the response status is <code>` (a 3-digit code or `<status>` in an Outline).

## API-07 Happy path asserts shape
At least one 2xx scenario with a body (anything but 204) also asserts the payload shape:
`And the response body matches schema "<SchemaName>"` and the specific fields with
`And the response field "<json path>" equals <value>`.

## API-08 Error cases are tabulated
Error cases (scenarios whose **first** asserted status is 4xx) live in a `Scenario Outline` whose `Examples:` table has the columns
`status` and `code` (the error code of the API error model). Single-row tables are fine.
Error scenarios also assert `And the response body matches schema "Error"`.
A follow-up check inside a successful scenario (e.g. `GET` after `DELETE` returns 404) is not an error case.

## API-09 Traceability
Every scenario (and Outline) carries `@AC-<n>` tags (n = position in the ticket).

## API-10 Non-functional
Performance criteria are separate scenarios tagged `@performance` with an explicit
threshold step: `Then the response time is below <N> ms`.

## API-11 Forbidden in api features
- UI vocabulary: `click`, `page`, `button`, `I see`, `navigate`, `shopper`.
- Database vocabulary: `table`, `row`, `SQL`, `index`, `migration`. Use the db domain for those.
- Ambiguous acceptance criteria get a `# TODO(clarify): AC-<n> <question>` comment above the scenario.
