# 0002 products_price_check

```sql
-- up
ALTER TABLE products
  ADD CONSTRAINT products_price_non_negative CHECK (price >= 0);
-- down
ALTER TABLE products DROP CONSTRAINT products_price_non_negative;
```

Behaviour: when an existing row violates the check, `ADD CONSTRAINT` fails and the whole
migration transaction rolls back (version stays 0001).
