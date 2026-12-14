# Customer data rules

## Unique email
A customer is identified by a lower-cased, trimmed email address. Signup does not enforce this today, which creates
duplicates that differ only by case or spaces.

## Deduplication rule
Never delete customers. Keep the oldest record and set merged_into on the newer copies so the merge can be undone.

## Email format
Emails must match name@domain.tld. Invalid emails are flagged for review by the support team, not changed automatically.

## Prices
Product prices are decimal amounts. Storing them as text breaks sorting, sums and the payments service.
