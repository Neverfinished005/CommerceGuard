CREATE SCHEMA IF NOT EXISTS cg;
SET LOCAL search_path TO cg;
CREATE TABLE IF NOT EXISTS orders (
 order_id text PRIMARY KEY, status text NOT NULL, purchased timestamp NOT NULL,
 delivered timestamp, estimated timestamp NOT NULL, customer_key text NOT NULL
);
CREATE TABLE IF NOT EXISTS items (
 order_id text REFERENCES orders, item_no integer, seller_id text NOT NULL,
 price numeric(14,2) NOT NULL CHECK(price>=0), freight numeric(14,2) NOT NULL CHECK(freight>=0),
 PRIMARY KEY(order_id,item_no)
);
CREATE TABLE IF NOT EXISTS payments (
 order_id text REFERENCES orders, seq integer, amount numeric(14,2) NOT NULL CHECK(amount>=0),
 PRIMARY KEY(order_id,seq)
);
CREATE TABLE IF NOT EXISTS retail (
 invoice text NOT NULL, stock text NOT NULL, quantity integer NOT NULL,
 invoiced timestamp NOT NULL, unit_price numeric NOT NULL, country text NOT NULL
);
CREATE TABLE IF NOT EXISTS payment_detail (order_id text, seq integer, method text NOT NULL, installments int NOT NULL, amount numeric(14,2) NOT NULL, PRIMARY KEY(order_id,seq));
CREATE TABLE IF NOT EXISTS load_history (run_id bigserial PRIMARY KEY, loaded_at timestamptz DEFAULT now(), source_name text, digest text, row_count bigint, changed bigint);

-- Reduce both sides to one row per order before joining split payments.
CREATE OR REPLACE VIEW reconciliation AS
WITH billed AS (
 SELECT order_id, sum(price+freight) AS expected_brl FROM items GROUP BY 1
), paid AS (
 SELECT order_id, sum(amount) AS paid_brl FROM payments GROUP BY 1
), totals AS (
 SELECT order_id, status, purchased::date AS purchase_date, expected_brl, paid_brl,
        paid_brl-expected_brl AS gap_brl, delivered::date-estimated::date AS delay_days,
        count(*) OVER (PARTITION BY customer_key) AS customer_orders
 FROM orders LEFT JOIN billed USING(order_id) LEFT JOIN paid USING(order_id)
)
SELECT *, CASE WHEN expected_brl IS NULL AND paid_brl IS NULL THEN 'Missing both'
 WHEN expected_brl IS NULL THEN 'Missing items' WHEN paid_brl IS NULL THEN 'Missing payment'
 WHEN gap_brl=0 THEN 'Exact' WHEN abs(gap_brl)<=0.01 THEN 'Within cent'
 WHEN gap_brl>0 THEN 'Above expected' ELSE 'Below expected' END AS result
FROM totals;

CREATE OR REPLACE VIEW seller_review AS
WITH attributed AS (
 SELECT DISTINCT seller_id, order_id FROM items
), rates AS (
 SELECT seller_id, count(*) AS delivered_orders,
 count(*) FILTER (WHERE delay_days>0) AS late_orders,
 count(*) FILTER (WHERE abs(gap_brl)>0.01) AS flagged_orders
 FROM attributed JOIN reconciliation USING(order_id)
 WHERE status='delivered' AND delay_days IS NOT NULL GROUP BY 1
)
SELECT *, round(100.0*late_orders/delivered_orders,2) AS late_pct,
 dense_rank() OVER (ORDER BY late_orders::numeric/delivered_orders DESC) AS delay_rank
FROM rates WHERE delivered_orders>=50;

CREATE OR REPLACE VIEW cancellations AS
SELECT date_trunc('month',invoiced)::date AS month, country,
 count(DISTINCT invoice) AS cancellation_invoices, count(*) AS cancellation_lines,
 sum(-quantity) AS units, round(sum(-quantity*unit_price),2) AS cancelled_gbp
FROM retail WHERE upper(invoice) LIKE 'C%' AND quantity<0 AND unit_price>0
GROUP BY 1,2;

CREATE TABLE IF NOT EXISTS order_context (
 order_id text PRIMARY KEY REFERENCES orders, customer_state text NOT NULL,
 categories text, seller_states text, review_score numeric CHECK(review_score BETWEEN 1 AND 5)
);
