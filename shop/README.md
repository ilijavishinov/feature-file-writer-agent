# Web shop: system under test (specification only)

There is no running application. This folder describes the shop well enough that the
agent can write realistic Gherkin. **It is read-only context**: hooks deny any agent
write here.

| Domain | Folder | What lives there | Tests go to |
|---|---|---|---|
| `ui` | [`ui/pages/`](ui/pages/) | storefront pages, visible elements, URL/query behaviour | `features/ui/<page>/` |
| `api` | [`api/endpoints/`](api/endpoints/) | REST resources `/products`, `/cart`, `/orders`, schemas, error model | `features/api/<resource>/` |
| `db` | [`db/schema.md`](db/schema.md), [`db/migrations/`](db/migrations/) | tables, constraints, indexes, migration history | `features/db/<table>/` |

Shared facts:
- Currency is EUR, amounts are decimals with 2 places, rounding is half-up at the end of a calculation.
- VAT is 21 %.
- IDs: carts and orders use UUID v4, products use positive integers, customers use UUID v4.
- Test environment: `https://shop.test` (ui), `https://api.shop.test/v1` (api), PostgreSQL 16 `shop_test` (db).
