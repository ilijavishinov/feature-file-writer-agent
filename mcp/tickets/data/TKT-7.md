---
id: TKT-7
title: Low-stock warning on product detail
status: To Do
labels: [storefront, database, inventory]
reporter: merchandising
---
## Description
Shoppers should know when a product is about to sell out. The product detail page shows a low-stock hint, and the database must guarantee that stock can never go negative, because negative stock currently shows up as "In stock".

## Acceptance criteria
1. When a product's stock is between 1 and 5, the product detail page shows "Only N left" instead of "In stock".
2. When stock is above 5, the page shows "In stock" and no low-stock hint.
3. When stock is 0, the page shows "Out of stock" and the "Add to cart" button is disabled.
4. `products.stock` rejects negative values (new constraint); existing rows are unaffected, and the migration fails if any existing row has negative stock.
