-- Demo client database ("crm"). Recreated by POST /api/demo/reset.
-- Planted issues: 127 duplicate customers, 9 invalid emails, price stored as TEXT
-- (12 values with comma decimals), 7 employees without department, 5 orphan orders.
DROP SCHEMA IF EXISTS crm CASCADE;
DROP SCHEMA IF EXISTS staging CASCADE;
CREATE SCHEMA crm;
CREATE SCHEMA staging;

CREATE TABLE crm.customers (
    id          serial PRIMARY KEY,
    full_name   text NOT NULL,
    email       text,
    merged_into int,
    created_at  timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE crm.products (
    sku   text PRIMARY KEY,
    name  text NOT NULL,
    price text NOT NULL            -- wrong type on purpose
);

CREATE TABLE crm.orders (
    order_id    int PRIMARY KEY,
    customer_id int,               -- no FK on purpose
    sku         text,
    quantity    int NOT NULL,
    amount      numeric(10,2) NOT NULL,
    order_date  date NOT NULL,
    batch_id    int NOT NULL DEFAULT 0
);

CREATE TABLE crm.employees (
    id         serial PRIMARY KEY,
    full_name  text NOT NULL,
    department text
);

CREATE TABLE staging.orders_raw (
    batch_id int NOT NULL,
    payload  jsonb NOT NULL
);

INSERT INTO crm.customers (full_name, email, created_at)
SELECT 'Customer ' || g, 'customer' || g || '@example.com', now() - (g || ' days')::interval
FROM generate_series(1, 600) g;

-- 127 duplicates: same mailbox, different case or padding
INSERT INTO crm.customers (full_name, email, created_at)
SELECT 'Customer ' || g, CASE WHEN g % 2 = 0 THEN upper('customer' || g || '@example.com')
                              ELSE ' customer' || g || '@example.com ' END, now()
FROM generate_series(1, 127) g;

INSERT INTO crm.customers (full_name, email) VALUES
 ('Bad Email 1', 'jdoe@@example.com'), ('Bad Email 2', 'mike.example.com'), ('Bad Email 3', 'sara@example'),
 ('Bad Email 4', 'no-at-sign'), ('Bad Email 5', 'two@@at.com'), ('Bad Email 6', 'space in@example.com'),
 ('Bad Email 7', '@example.com'), ('Bad Email 8', 'trailing.dot@example.'), ('Bad Email 9', 'x@y');

INSERT INTO crm.products (sku, name, price)
SELECT 'P-' || (2200 + g), 'Product ' || g,
       to_char(5 + g * 1.5, 'FM999990.00')
FROM generate_series(1, 40) g;
UPDATE crm.products SET price = replace(price, '.', ',') WHERE sku <= 'P-2212';

INSERT INTO crm.orders (order_id, customer_id, sku, quantity, amount, order_date)
SELECT 80000 + g, 1 + (g % 600), 'P-' || (2201 + g % 40), 1 + g % 3, 10 + (g % 90), current_date - (1 + g % 60)
FROM generate_series(1, 2000) g;
-- orphans: customer that does not exist
UPDATE crm.orders SET customer_id = 99000 + order_id % 5 WHERE order_id BETWEEN 80001 AND 80005;

INSERT INTO crm.employees (full_name, department)
SELECT 'Employee ' || g, CASE WHEN g <= 7 THEN NULL ELSE (ARRAY['Sales','Support','Finance','Ops'])[1 + g % 4] END
FROM generate_series(1, 50) g;
