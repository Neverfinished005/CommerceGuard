CREATE INDEX IF NOT EXISTS orders_purchase_idx ON orders(purchased);
CREATE INDEX IF NOT EXISTS items_seller_idx ON items(seller_id,order_id);
CREATE OR REPLACE VIEW payment_profile AS
WITH lines AS (
 SELECT *, count(*) OVER(PARTITION BY order_id, method, amount, installments) AS repeats
 FROM payment_detail
)
SELECT order_id, count(*) AS payment_lines, bool_or(repeats>1) AS repeated_payment,
 string_agg(DISTINCT method, '+' ORDER BY method) AS methods,
 max(installments) AS max_installments
FROM lines GROUP BY order_id;

-- The order fact is rebuilt from the current snapshot. Persist dimension keys for drill-down.
CREATE TABLE IF NOT EXISTS dim_date (
 day date PRIMARY KEY, month_start date NOT NULL, quarter_no int NOT NULL
);
INSERT INTO dim_date
SELECT DISTINCT purchased::date,date_trunc('month',purchased)::date,extract(quarter FROM purchased)
FROM orders ON CONFLICT DO NOTHING;
CREATE TABLE IF NOT EXISTS dim_customer (customer_key text PRIMARY KEY);
INSERT INTO dim_customer SELECT DISTINCT customer_key FROM orders ON CONFLICT DO NOTHING;
CREATE TABLE IF NOT EXISTS dim_seller (seller_id text PRIMARY KEY);
INSERT INTO dim_seller SELECT DISTINCT seller_id FROM items ON CONFLICT DO NOTHING;
CREATE TABLE IF NOT EXISTS fact_order (
 order_id text PRIMARY KEY, customer_key text REFERENCES dim_customer,
 purchase_date date REFERENCES dim_date, status text, expected_brl numeric, paid_brl numeric,
 gap_brl numeric, delay_days int, customer_orders bigint, result text, methods text,
 payment_lines bigint, repeated_payment boolean, max_installments int, delivery_month date
);
TRUNCATE fact_order;
INSERT INTO fact_order
SELECT r.order_id,o.customer_key,r.purchase_date,r.status,r.expected_brl,r.paid_brl,
 r.gap_brl,r.delay_days,r.customer_orders,r.result,p.methods,p.payment_lines,
 p.repeated_payment,p.max_installments,date_trunc('month',o.delivered)::date
FROM reconciliation r JOIN orders o USING(order_id) LEFT JOIN payment_profile p USING(order_id);
ANALYZE fact_order;
CREATE OR REPLACE VIEW review_queue AS
WITH bounds AS (
 SELECT percentile_disc(.25) WITHIN GROUP(ORDER BY abs(gap_brl)) AS q1,
 percentile_disc(.75) WITHIN GROUP(ORDER BY abs(gap_brl)) AS q3
 FROM fact_order WHERE status='delivered' AND abs(gap_brl)>0.01
), signals AS (
 SELECT f.*, abs(gap_brl)>q3+1.5*(q3-q1) AS extreme_gap,
 CASE WHEN expected_brl IS NULL OR paid_brl IS NULL THEN 60
      WHEN abs(gap_brl)>0.01 THEN 35 ELSE 0 END AS base
 FROM fact_order f CROSS JOIN bounds WHERE status='delivered'
), scored AS (
 SELECT *, base + CASE WHEN extreme_gap THEN 25 ELSE 0 END
 + CASE WHEN repeated_payment THEN 15 ELSE 0 END
 + CASE WHEN delay_days>7 THEN 10 ELSE 0 END AS priority
 FROM signals WHERE base>0 OR repeated_payment OR delay_days>7
)
SELECT row_number() OVER(ORDER BY priority DESC, abs(gap_brl) DESC NULLS LAST,order_id) AS position,
 order_id,purchase_date,result,expected_brl,paid_brl,gap_brl,methods,payment_lines,
 max_installments,repeated_payment,delay_days,extreme_gap,priority
FROM scored;

CREATE OR REPLACE VIEW delivery AS
SELECT month_start, count(*) AS orders, count(delay_days) AS dated,
 count(*) FILTER(WHERE delay_days>0) AS late,
 count(*) FILTER(WHERE delay_days>7) AS over_week,
 percentile_disc(.95) WITHIN GROUP(ORDER BY delay_days) AS p95_days,
 count(*) FILTER(WHERE delivery_month<>month_start) AS different_month,
 count(*) FILTER(WHERE customer_orders>1) AS repeat_buyer_orders
FROM fact_order JOIN dim_date ON purchase_date=day WHERE status='delivered' GROUP BY 1;

CREATE OR REPLACE VIEW simulated_refunds AS
WITH ledger(case_id,event_id,kind,brl) AS (VALUES
 (1,1,'approved',100),(1,2,'refund',100),
 (2,1,'approved',80),(2,2,'refund',50),
 (3,1,'approved',40),(3,2,'refund',40),(3,3,'refund',40),
 (4,1,'approved',30),(5,1,'refund',25)
), totals AS (
 SELECT case_id,coalesce(sum(brl) FILTER(WHERE kind='approved'),0) AS approved,
 coalesce(sum(brl) FILTER(WHERE kind='refund'),0) AS refunded FROM ledger GROUP BY 1
)
SELECT 'SIMULATED ONLY' AS source,case_id,approved,refunded,approved-refunded AS balance,
 CASE WHEN approved=0 THEN 'Unapproved' WHEN refunded=0 THEN 'Missing'
 WHEN approved>refunded THEN 'Partial' WHEN approved<refunded THEN 'Excess'
 ELSE 'Balanced' END AS outcome FROM totals;

CREATE OR REPLACE VIEW service_quality AS
SELECT customer_state, CASE WHEN delay_days IS NULL THEN 'Unknown'
 WHEN delay_days>0 THEN 'Late' ELSE 'On time' END AS delivery_group,
 count(*) AS orders, count(review_score) AS reviewed,
 round(avg(review_score),2) AS mean_rating,
 count(*) FILTER (WHERE review_score<=2) AS low_ratings
FROM fact_order JOIN order_context USING(order_id)
WHERE status='delivered' GROUP BY 1,2;

CREATE OR REPLACE VIEW cancellation_control AS
SELECT CASE WHEN upper(invoice) LIKE 'C%' AND quantity<0 AND unit_price>0 THEN 'Included'
 WHEN upper(invoice) LIKE 'C%' THEN 'Excluded cancellation'
 WHEN quantity<0 THEN 'Other negative quantity'
 ELSE 'Other lines' END AS classification, count(*) AS source_lines,
 round(sum(quantity*unit_price),2) AS signed_gbp
FROM retail GROUP BY 1;
