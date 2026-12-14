# Resource: cart

## POST /cart
Creates an empty cart. 201 → `Cart`.

## GET /cart/{id}
- 200 → `Cart`
- 404 `CART_NOT_FOUND`
- 400 `MALFORMED_ID` (not a UUID)

## POST /cart/{id}/items
Body `{ "productId": 1, "quantity": 2 }` → 200 `Cart`. 422 when the quantity is < 1 or > stock.

## DELETE /cart/{id}/items/{productId}
Removes one line → 200 `Cart`.

## Schema `Cart`
| Field | Type |
|---|---|
| `id` | string (uuid) |
| `customerId` | string (uuid) or null |
| `items` | array of `CartItem` (`productId`, `name`, `unitPrice`, `quantity`, `lineTotal`) |
| `createdAt`, `updatedAt` | string (date-time) |

> Planned work (tickets): `GET /cart/{id}/total` (TKT-2), `DELETE /cart/{id}` (TKT-6).
