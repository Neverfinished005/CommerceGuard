# Day 1 · Why CommerceGuard exists

**Goal** Explain what a row represents, where the money comes from and which decisions the evidence supports. Allow 35 minutes. Start with the local Review.html in reports.

## 1. Play the analyst (5 minutes)

Finance can check 100 cases today. Operations wants to know which orders deserve attention. A customer payment may differ from merchandise plus freight. The analyst has to separate missing evidence, tiny rounding differences and larger discrepancies before sending cases to finance.

Olist holds 99,441 Brazilian orders. UCI has 541,909 UK retail lines from another business. A third source contains five fictional refund examples. Keep those three stories separate. Only Olist feeds the order queue.

## 2. Trace one order (10 minutes)

Choose Queue, clear the search and click the first row. Confirm the order ID starts with b7579d24. The customer and seller are in São Paulo state. The order contains small appliances.

| Evidence | What it means |
|---|---|
| R$466.28 | Total item prices plus freight |
| R$504.37 | Total recorded payments |
| +R$38.09 | Paid minus expected |
| 6 instalments | Payment schedule. The recorded total already covers the transaction. |
| 14 days | Delivery after the promised calendar date |
| 70 points | 35 for the gap, 25 for its unusually large size and 10 for a delay over a week |

Request the item invoice and payment schedule first. Settlement and fee records would help explain the gap. The available data cannot tell us who kept the difference. The customer rating of 1 adds context and does not contribute to this score.

## 3. Learn the grain (10 minutes)

Grain means what a single row represents. Orders has one row per order. Items has one row per order and item number. Payments has one row per order and payment sequence. The reporting fact returns to one row per order.

Try this fictional example on paper. One order contains two items including freight worth R$11 and R$22. The buyer pays R$20 by card and R$13 by voucher. Draw every possible item/payment pair. How many rows result? Sum both sides. Does checking just the difference catch the mistake?

<details><summary>Check your work</summary>

Four pairs give 11/20, 11/13, 22/20 and 22/13. The joined totals are both R$66. The zero difference hides the error. Summing each side separately first gives the correct R$33 on both sides. This is why we test the totals in addition to the gaps.

</details>

## 4. Explain the architecture (5 minutes)

Trace this path without reading the code.

1. The source ZIPs hold original records. File hashes detect unexpected revisions.
2. Python and pandas select fields and prepare records. PostgreSQL rejects duplicate keys.
3. SQL aggregates each side to order grain. It preserves missing values so analysts can see missing evidence.
4. The fact table combines payment and delivery signals. The queue ranks delivered cases for human review.
5. Excel, the local dashboard and the Tableau package use exports from the same model.

Explain why only 299 of 303 larger gaps enter the delivered queue. Then explain why the queue contains 3,420 rows. Hint: other signals include missing payment, repeated payment patterns and long delays. Signals overlap.

## 5. Exit interview (5 minutes)

Answer without notes. What is the business problem? Why do we aggregate before joining? What documents would explain the first case? Why would claiming R$3,230.30 in recovered revenue be misleading?

Move to Day 2 after you can sketch the flow, solve the two-item example and defend a recommendation in your own words.
