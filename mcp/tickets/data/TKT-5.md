---
id: TKT-5
title: Order history performance
status: To Do
labels: [backend, database, performance]
reporter: support
---
## Description
`GET /orders?customer={id}` is slow for customers with many orders.

## Acceptance criteria
1. An index exists on `orders.customer_id`.
2. The endpoint returns the same results before and after the index is added.
3. Results are paginated (`page`, `pageSize`); default page size is 20; pages beyond the last return an empty list with 200.
4. Response time for a customer with 10 000 orders is under 500 ms.
