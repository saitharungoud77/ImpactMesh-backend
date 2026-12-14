# payments-api runbook

## Dependencies
payments-api reads crm.orders and calls customers-api to load the customer for each order.

## 502 errors
A 502 means the upstream customer lookup failed. Check orders.customer_id for NULLs or ids that do not exist in customers.

## Replays
Failed POST /v1/payments requests are safe to replay once the order data is fixed: the endpoint is idempotent per order_id.
