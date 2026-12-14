# Resource: products

## GET /products
Query: `category` (slug), `minPrice`, `maxPrice` (decimal ≥ 0), `page`, `pageSize`.
- 200 → paginated list of `Product`.
- 400 `VALIDATION_ERROR` when `minPrice > maxPrice` or a value is not numeric.

## GET /products/{id}
- 200 → `Product`
- 404 `PRODUCT_NOT_FOUND`
- 400 `MALFORMED_ID` (non-integer id)

## Schema `Product`
| Field | Type | Notes |
|---|---|---|
| `id` | integer | > 0 |
| `name` | string | |
| `category` | string | slug |
| `price` | number | 2 decimals, ≥ 0 |
| `stock` | integer | ≥ 0 |
| `active` | boolean | inactive products are never listed |
