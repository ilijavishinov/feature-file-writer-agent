# Page: checkout (`/checkout`)

| Element | Description |
|---|---|
| Order summary | Read-only list of cart items and totals |
| Shipping form | Name, Street, City, Postal code, Country (all required) |
| Place order | Button "Place order", shows a spinner while submitting |
| Error banner | Toast with the error text, e.g. "We could not place your order. Please try again." |

Submitting calls `POST /orders`. On success the shopper is routed to
`/checkout/confirmation/{orderNumber}`. On failure the shopper stays on `/checkout`, the
form keeps its values and the error banner is shown.
