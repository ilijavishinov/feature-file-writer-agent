# Storefront pages

| Page id (used in tags/paths) | Route | Spec |
|---|---|---|
| `product-listing` | `/products` | [product-listing.md](product-listing.md) |
| `product-detail` | `/products/{productId}` | [product-detail.md](product-detail.md) |
| `cart` | `/cart` | [cart.md](cart.md) |
| `checkout` | `/checkout` | [checkout.md](checkout.md) |
| `confirmation` | `/checkout/confirmation/{orderNumber}` | [confirmation.md](confirmation.md) |

Global layout: a header with the logo, a search box and a cart badge (item count), and a footer.
Error and info messages appear in a toast region (`role="status"`) at the top of the main content.
The shop is a single-page app: navigation inside the storefront does not reload the document.
