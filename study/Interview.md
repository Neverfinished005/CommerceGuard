# CommerceGuard interview rehearsal

## 45-second introduction

I built CommerceGuard to answer a finance team's question. If analysts have time to check 100 orders, where should they start? I used pandas and PostgreSQL to compare item prices plus freight with recorded payments across 99,441 orders. I aggregated each side separately because multiple items and split payments can multiply the amounts in a join. I then built a review queue using payment discrepancies, missing evidence and delivery delays. The first 100 cases covered 76.6% of absolute discrepancies above one cent on delivered orders. Confirming the cause would require settlement records.

## Five-minute live demonstration

1. **0–1 min** Open the Summary sheet. Explain the 303 gaps and the 299 delivered subset. Keep the missing payment separate.
2. **1–2 min** In Review.html choose Extreme gap. Inspect the top case. Calculate 504.37 minus 466.28 and explain the 35, 25 and 10 point components.
3. **2–3 min** Open sql/model.sql. Draw a two-item, two-payment example and identify the control that catches inflated totals even when the difference is zero.
4. **3–4 min** Show Capacity. Divide 2,474.24 by 3,230.30. Compare taking 100 cases with reviewing all 300 financial exceptions.
5. **4–5 min** Explain why the British cancellation data and simulated refund ledger stay separate. Propose a pilot with verified settlement outcomes.

## Closed-book assessment

Score each task from zero to two. Give one point for the correct result and a second for explaining the reasoning. Record the actual answers before looking at the notes.

- Write the two aggregated queries and a join that preserves missing payments.
- Explain what happens when an order has three items and two equal payments.
- Reconcile 303, 299, 300 and 3,420 without double counting.
- Change the delay threshold in a disposable schema and test both boundary days.
- Explain why the observed coverage cannot establish fraud accuracy or recovered cash.

Repeat any task you cannot explain independently. For a follow-up ask what would change if refunds arrived after month-end. Discuss event dates, reporting cutoffs and matching by transaction key.
