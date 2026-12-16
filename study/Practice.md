# Practical study and interview plan

Start with Day-1.md. For each subsequent day, explain the work aloud, make the change in a disposable copy, then test your answer against the control totals.

| Day | Exercise | Evidence of understanding |
|---|---|---|
| 2 · Python | Trace sources() through context_data.py. Remove one customer from a copy and predict the null and constraint behaviour. | Explain why left joins and cardinality checks have different jobs. |
| 3 · SQL | Draw primary keys and foreign keys from sql/model.sql. Count orders by status and find orders without payments with a left join. | Identify the one missing payment. Explain NULL versus zero. |
| 4 · Reconciliation | Recreate the two aggregation CTEs from memory. Compare with sql/checks.sql. Change the tolerance to five cents in an exploratory SELECT. | Explain why the unsafe join inflates money and why the case count falls or stays constant when tolerance increases. |
| 5 · Excel | Import Orders.pq with ReportsFolder set. Create a pivot with result in rows, status as a filter and order ID count as values. | Confirm 260 above and 39 below for delivered orders. Explain why netting hides discrepancies. |
| 6 · Tableau | Select a month on Investigation and compare order IDs with the matching purchase month in Queue.csv. Clear selection. | Verify 3,420 distinct orders return. Rebuild the action manually if needed and describe its source, target and field. |
| 7 · Interview | Present the deck in five minutes and answer the questions below. Modify the delay rule to 10 days in a test schema and add boundary tests. | Defend the chosen metric, quantify limitations and explain a failing test. |

## Mock interview

1. How can two incorrect totals reconcile? Demonstrate a two-by-two join.
2. How would you investigate missing payments? Check source completeness, status, settlement dates and payment identifiers before escalation.
3. Why use IQR? It provides a distribution-based screening threshold. Recompute it by time window to test stability.
4. Is 76.6% model accuracy? It is the share of historical absolute discrepancy amounts in 100 ranked cases. Real outcomes require independent review.
5. How would you validate priorities? Compare against amount-only and random samples, including lower-ranked orders. Measure confirmed findings per hour.
6. How would you handle updated files? Verify provenance, review checksums, run staging checks, compare counts and inspect the audit. Source deletions require explicit reconciliation.
7. Do low ratings prove delivery delays caused dissatisfaction? Check seller, product and destination mix, missing reviews and selection bias before making causal claims.

## Draft résumé bullets for use after independent review

- Built a pandas and PostgreSQL reconciliation pipeline for 99,441 Olist orders, preserving order totals across 112,650 item lines and 103,886 payment records.
- Developed an interactive review queue and automated Excel reports that surfaced 299 delivered orders with payment discrepancies exceeding R$0.01.

Avoid claims of recovered revenue, fraud accuracy or production deployment. Confirm desktop functionality before claiming Tableau or Power Query delivery.
