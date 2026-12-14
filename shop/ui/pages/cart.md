# Page: cart (`/cart`)

| Element | Description |
|---|---|
| Line items | Name, unit price, quantity stepper, line total, "Remove" link |
| Summary | "Subtotal", "VAT (21%)", "Total" |
| Checkout button | "Proceed to checkout", disabled for an empty cart |
| Discard cart | Link "Empty cart" asks "Remove all items?" (Yes / Cancel) |
| Empty state | "Your cart is empty" with a "Continue shopping" link |

The summary values come from `GET /cart/{id}/total` (when available), otherwise they are computed from `GET /cart/{id}`.
