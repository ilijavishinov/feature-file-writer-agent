# Migrations

Tool: plain SQL migrations, `NNNN_<name>.up.sql` / `NNNN_<name>.down.sql`, applied in order.
Every migration MUST have a down migration. Migrations run inside one transaction.

| Version | Name | Summary |
|---|---|---|
| 0001 | initial_schema | products, carts, cart_items, orders, order_items |
| 0002 | products_price_check | `products_price_non_negative` CHECK |
| 0003 | carts_created_by | adds `carts.created_by` |
| 0004 | orders_order_number_unique | UNIQUE on `orders.order_number` |

Details: [0002_products_price_check.md](0002_products_price_check.md) (a typical constraint migration).
