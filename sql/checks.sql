SET search_path TO cg;
-- Compare the unsafe line join with the order-level control.
SELECT sum(price+freight) AS inflated_brl, sum(amount) AS inflated_payments
FROM items JOIN payments USING(order_id);
SELECT sum(expected_brl),sum(paid_brl) FROM fact_order
WHERE expected_brl IS NOT NULL AND paid_brl IS NOT NULL;
-- Examine cardinality estimates and actual work for a selective seller lookup.
EXPLAIN (ANALYZE,BUFFERS)
SELECT order_id, sum(price+freight) FROM items
WHERE seller_id=(SELECT min(seller_id) FROM dim_seller) GROUP BY order_id;
-- Compare instalment cohorts using all delivered orders as the denominator.
SELECT methods,max_installments,count(*) AS orders,
 count(*) FILTER(WHERE abs(gap_brl)>0.01) AS flagged,
 round(100.0*count(*) FILTER(WHERE abs(gap_brl)>0.01)/count(*),3) AS flagged_pct
FROM fact_order WHERE status='delivered' GROUP BY 1,2 ORDER BY 3 DESC;
