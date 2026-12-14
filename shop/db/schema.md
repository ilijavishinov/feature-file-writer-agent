# Database schema (PostgreSQL 16, database `shop_test`)

Current migration version: **0004**. See [migrations/](migrations/).

## products
| Column | Type | Constraints |
|---|---|---|
| id | serial | PK |
| name | text | NOT NULL |
| category | text | NOT NULL |
| price | numeric(10,2) | NOT NULL, CHECK `products_price_non_negative` (price >= 0) |
| stock | integer | NOT NULL DEFAULT 0 |
| active | boolean | NOT NULL DEFAULT true |

## carts
| Column | Type | Constraints |
|---|---|---|
| id | uuid | PK |
| customer_id | uuid | NULL |
| created_at | timestamptz | NOT NULL DEFAULT now() |
| updated_at | timestamptz | NOT NULL DEFAULT now() |
| created_by | text | NOT NULL DEFAULT 'storefront' (`'automation'` for test-run rows) |

`cart_items(cart_id uuid FK → carts.id ON DELETE CASCADE, product_id FK → products.id, quantity int NOT NULL)`

## orders
| Column | Type | Constraints |
|---|---|---|
| id | bigserial | PK |
| order_number | text | NOT NULL, UNIQUE `orders_order_number_key` |
| customer_id | uuid | NOT NULL (**no index yet**, see TKT-5) |
| status | text | NOT NULL |
| subtotal, tax, total | numeric(10,2) | NOT NULL |
| created_at | timestamptz | NOT NULL DEFAULT now() |

## order_items
| Column | Type | Constraints |
|---|---|---|
| id | bigserial | PK |
| order_id | bigint | FK → orders.id ON DELETE CASCADE |
| product_id | integer | FK → products.id |
| quantity | integer | NOT NULL (**any integer accepted today**, see TKT-3) |
| unit_price | numeric(10,2) | NOT NULL |

## Test-data rules
- Every test creates its own rows, marked with `created_by = 'automation'` (carts) or a
  `test_run_id` comment in seed fixtures, and removes them in its cleanup step.
- Tests never modify or delete rows they did not create.
