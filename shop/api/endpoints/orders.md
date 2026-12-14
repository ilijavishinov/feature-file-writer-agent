# Resource: orders

## POST /orders
Body `{ "cartId": "uuid", "customerId": "uuid", "shippingAddress": { ... } }`
- 201 → `Order` (with `orderNumber`), and a `Location: /orders/{orderNumber}` header.
- 400 `VALIDATION_ERROR` (missing fields), `MALFORMED_ID`.
- 404 `CART_NOT_FOUND`.
- 422 `CART_EMPTY`: the cart has no items, and no order is created.

## GET /orders/{orderNumber}
200 → `Order`, 404 `ORDER_NOT_FOUND`.

## GET /orders?customer={customerId}
Lists the customer's orders, newest first.
- 200 → `Order[]`. Currently **unpaginated** (see TKT-5).
- 400 `MALFORMED_ID`.

## Schema `Order`
| Field | Type |
|---|---|
| `orderNumber` | string, pattern `^ORD-\d{6}$` |
| `customerId` | string (uuid) |
| `items` | array of `OrderItem` (`productId`, `name`, `unitPrice`, `quantity`, `lineTotal`) |
| `subtotal`, `tax`, `total` | number |
| `status` | `PLACED` \| `PAID` \| `SHIPPED` \| `CANCELLED` |
| `createdAt` | string (date-time) |
