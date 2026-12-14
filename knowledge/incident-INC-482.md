# Incident INC-482: payments failing after vendor file change

## Summary
In March the vendor renamed a column in the orders file. The ETL loaded orders without customer links and
payments-api returned 502 for every affected order.

## Root cause
The vendor file header changed (customer_id renamed). The pipeline loaded rows before validating the contract,
leaving NULL customer_id values in crm.orders.

## Resolution
Added a column alias in the pipeline config, re-ran the job, then replayed the failed payment requests.
Follow-up: add NOT NULL on orders.customer_id and a foreign key to customers.
