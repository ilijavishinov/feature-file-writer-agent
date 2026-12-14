# REST API (`https://api.shop.test/v1`)

| Resource id (used in tags/paths) | Spec |
|---|---|
| `products` | [products.md](products.md) |
| `cart` | [cart.md](cart.md) |
| `orders` | [orders.md](orders.md) |

## Conventions of the API itself
- JSON only, `Content-Type: application/json; charset=utf-8`.
- Monetary amounts are JSON numbers with 2 decimals.
- Error model (every 4xx/5xx):
  ```json
  { "error": { "code": "CART_NOT_FOUND", "message": "human readable", "traceId": "uuid" } }
  ```
- Standard error codes: `400 VALIDATION_ERROR` / `MALFORMED_ID`, `404 *_NOT_FOUND`, `409 CONFLICT`, `422 UNPROCESSABLE`, `500 INTERNAL`.
- Pagination (list endpoints): query `page` (1-based, default 1), `pageSize` (default 20, max 100). The response is wrapped as `{ "items": [], "page": 1, "pageSize": 20, "totalItems": 0 }`.
- Auth: none in the test environment. Customers are identified by `customer` query or body fields.
