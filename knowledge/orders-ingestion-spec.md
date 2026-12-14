# Orders ingestion spec v3

## Purpose
The job etl_daily_orders loads the vendor file orders_daily.csv into crm.orders every morning at 07:30.

## File contract
The vendor file must contain the columns order_id, customer_id, sku, quantity, amount and order_date.
customer_id is mandatory: every order must belong to an existing customer. Amounts use a dot as decimal separator.

## Schema changes
The vendor must announce column renames 14 days in advance. A renamed column is handled by adding an alias in
the pipeline configuration (for example customer_ref -> customer_id) and re-running the job. Never edit loaded rows by hand.

## Failure handling
If quality_check fails, downstream consumers such as payments-api must not process the affected batch.
Re-running the job after a fix is safe: the load is an upsert on order_id.
