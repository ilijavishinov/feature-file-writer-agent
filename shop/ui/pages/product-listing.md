# Page: product-listing (`/products`)

Shows all active products as a grid of product cards (image, name, price, "Add to cart").

## Elements (user-visible names)
| Element | Description |
|---|---|
| Product grid | Cards sorted by name A→Z. Shows "Showing N products". |
| Category filter | Dropdown "Category" with "All categories" plus each category (Books, Electronics, Garden, Toys). |
| Price filter | Two numeric inputs "Min price" and "Max price" (EUR) and an "Apply" button. |
| Clear filters | Link "Clear filters", visible only while a filter is active. |
| Empty state | Text "No products match your filters". |

## URL / state behaviour
- Active filters are mirrored in the query string: `?category=books&minPrice=10&maxPrice=50`.
- Opening a URL with these parameters pre-applies the filters.
- Pagination: 24 cards per page, "Next"/"Previous" buttons, `?page=2`.

## Data source
Calls `GET /products` with the same query parameters (see `shop/api/endpoints/products.md`).
