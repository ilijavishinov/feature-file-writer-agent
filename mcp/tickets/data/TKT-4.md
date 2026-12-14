---
id: TKT-4
title: Checkout confirmation
status: To Do
labels: [storefront, checkout, backend]
reporter: product-owner
---
## Description
After the shopper submits checkout, the confirmation page must show the order number returned by `POST /orders`.

## Acceptance criteria
1. `POST /orders` with a valid cart returns 201 and an `orderNumber`.
2. `POST /orders` with an empty cart returns 422 and no order is created.
3. The confirmation page displays the returned `orderNumber` and the ordered items.
4. If order creation fails, the shopper stays on the checkout page and sees an error message.
