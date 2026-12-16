# CommerceGuard

**E-commerce payment reconciliation and delivery analytics** · Python · pandas · PostgreSQL · Tableau · Excel · Docker

A finance team can inspect 100 orders. Which cases should it open first? CommerceGuard ranks payment and delivery exceptions across 99,441 Brazilian orders. The first 100 cases contain 99 discrepancies worth R$2,474.24 in absolute differences and one missing payment.

![Tableau executive dashboard showing 3,420 review cases and priority distribution](presentation/tableau.png)

*Tableau Public desktop preview with order and seller identifiers removed. Select a month in the local workbook to inspect the review queue.*

<details>
<summary>Excel overview and review capacity</summary>

![Excel financial reconciliation and delivery overview](presentation/excel.png)

![Reviewing 100 cases covers 76.6% of absolute payment discrepancies](presentation/coverage.svg)

</details>

[Download the seven-slide briefing](presentation/CommerceGuard.pptx) · [Review the SQL model](sql/model.sql) · [See the scoring rules](sql/investigate.sql) · [Explore the tests](tests/)

### Three decisions behind the analysis

- **Aggregate before joining.** Joining line items directly to payment records inflates payments by R$4,461,854.54 on orders with both sides present. [Reproduce the comparison](sql/checks.sql).
- **Keep missing evidence visible.** One delivered order has no payment record. Finance needs the settlement data before drawing a conclusion.
- **Separate service quality from money.** Reviewers gave low ratings to 62.4% of reviewed late orders and 9.2% of reviewed on-time orders. Examine the product and destination mix before attributing causes.

The repository includes source code and aggregate results. Rebuild locally for the full interactive dashboard, Excel workbook and Tableau package. The [desktop checklist](dashboards/Validation.md) identifies remaining native application checks.

## Reproduce on macOS

Use Python 3.9.6 and Docker Compose. From this directory, run the setup once. Keep the generated password with the local Docker volume.

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
mkdir -p data/raw
curl -fLSs https://www.kaggle.com/api/v1/datasets/download/olistbr/brazilian-ecommerce -o data/raw/olist.zip
curl -fLSs https://archive.ics.uci.edu/static/public/352/online+retail.zip -o data/raw/retail.zip
test -f .env || (umask 077; echo "POSTGRES_PASSWORD=$(openssl rand -hex 24)" > .env)
```

Run the following to rebuild. The load updates six inputs in the local cg schema in one transaction. Stop the database with `docker compose stop` when finished.

```sh
docker compose up -d --wait
.venv/bin/python pipeline.py
.venv/bin/python -m unittest discover -s tests -v
```

## Data flow

```mermaid
flowchart LR
  O[Olist CSVs] --> P[Checksum and pandas extraction]
  U[UCI workbook] --> P
  P --> D[(PostgreSQL)]
  D --> R[Order reconciliation in BRL]
  R --> S[Seller review]
  D --> C[Cancellation activity in GBP]
  S --> E[Excel and CSV exports]
  R --> E
  C --> E
```

[Olist Brazilian E-Commerce](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) provides orders, items, payments and customers. Sum price plus freight and payment amounts separately before joining to orders. Compare paid minus expected in BRL. Null means missing evidence. Only absolute differences above one cent enter the discrepancy queue. A difference alone cannot establish loss or fraud.

Start with the Overview tab in reports/CommerceGuard.xlsx. Follow the review, delivery, ratings and audit links to inspect evidence. Filter Exceptions to delivered orders and review Below expected first. Orders.csv includes all orders. Negative delay means early delivery. Customer order counts span all statuses and the entire sample. Seller rankings include sellers with at least 50 dated deliveries. Multiple sellers can share an order, so delay and payment flags are contextual signals, not proof of seller responsibility.

[UCI Online Retail by Daqing Chen](https://doi.org/10.24432/C5BW33) is independent. Count negative-quantity, positive-price lines on C-prefixed invoices. Preserve repeated lines because the source lacks a reliable line key. Totals may include adjustments. Monthly country counts use distinct invoices within each group. Never join these rows to Olist or add GBP to BRL.

## Dashboard handoff

The pipeline also writes reports/Orders-local.pq with the local path set. Keep this file private. To use the portable script in Excel Power Query create a text parameter named ReportsFolder, then paste dashboards/Orders.pq into a blank query's Advanced Editor. For Tableau, import Orders.csv and plot monthly order counts by result with a status filter. Use Sellers.csv and Cancellations.csv as separate sources. Keep row-level exports private pending publication review.

## Investigating the results

Open reports/Review.html locally. Select **Extreme gap** to inspect 25 delivered orders accounting for R$1,303.44 of R$3,230.30 in absolute discrepancies over one cent. Start with payment receipts, fee terms and instalment schedules. Credit-card-only orders account for 271 of 299 discrepancies and 72,122 of 96,478 deliveries. This association cannot establish the cause. The dataset lacks settlement statements. Track the single delivered order without a payment separately.

Next compare Delivery with Sellers. Of 96,470 dated deliveries, 6,534 arrived late and 2,862 arrived over a week late. Eight delivered orders lack dates. Align reporting calendars before comparing monthly figures because 36,427 deliveries crossed a purchase-month boundary. Neither delivery date nor purchase date establishes settlement date. Repeat-buyer counts include the entire historical sample and must stay out of real-time prediction.

### Review policy

The score is an initial sorting rule chosen for this project. It has no labelled fraud outcomes or calibrated probabilities. Include delivered orders only. Assign 60 points for missing evidence or 35 for an absolute payment gap over one cent. Add 25 for an unusually large gap, 15 for multiple lines sharing method, amount and instalment count, and 10 for delivery over seven days late. Equal payments can be valid vouchers. Never automatically remove these lines. Break ties by absolute gap then ID. For statistical screening use the 75th percentile plus 1.5 times the interquartile range of absolute delivered discrepancies above one cent, with PostgreSQL discrete percentiles.

The SimulatedRefunds sheet contains five fictional approval and refund scenarios. Use these to test handling of partial, missing, excessive and unapproved payments. Keep them separate from actual UCI cancellation activity.

### Refresh and validation

The pipeline reads complete pinned archives, stages keyed Olist records and writes only new or changed rows. Removed keys cause a count mismatch and rollback. UCI has no stable line ID, so it uses whole-snapshot replacement when the fingerprint changes. The order fact refreshes fully. Audit records successful loads, not individual edit histories. Check source versions before updating checksums. Historical customer and seller attributes are unavailable for version tracking.

The order fact links customer and purchase date. Use items as the order-to-seller bridge. Aggregate before comparing payments. For database inspection run the queries in sql/checks.sql inside CommerceGuard. Run tests after generating reports. On macOS run `.venv/bin/python tests/browser.py` with Chrome installed to exercise the local report.

For Tableau use Queue.csv as the review source. Plot priority by purchase month, add a detail table keyed by order_id and configure a select filter action from the chart to the table, clearing to show all values. Compare the extreme-gap filter count with Excel. Keep the UCI and simulated views separate.

## Portfolio walkthrough

See [the seven-slide case study](presentation/CommerceGuard.pptx), [Day 1](study/Day-1.md), [practice and interview guide](study/Practice.md) and [desktop acceptance checklist](dashboards/Validation.md). Local outputs live under reports and are ignored by Git. Open Review.html, click the first case and trace the three components of its 70-point score.

The order context joins customers, seller states and translated product categories. It reduces repeated reviews to one mean per order before joining. Among reviewed deliveries, 3,979 of 6,381 late orders and 8,257 of 89,443 on-time orders had mean scores at most two. Investigate service patterns before attributing causes. The score does not use reviews.

The Capacity sheet measures historical queue coverage. The first 100 cases include 99 gaps totalling R$2,474.24 and one missing payment. Scoring uses the gaps directly, so this metric cannot validate fraud prediction. Review lower-ranked cases and compare analyst effort with a simple amount ranking before operational adoption.

To recreate the captioned video and slide deck for the pinned sources, install the optional packages with `.venv/bin/pip install -r requirements-media.txt`. Run `.venv/bin/python presentation/demo.py` with Chrome installed and `.venv/bin/python presentation/deck.py`. Captions and slides refer to this exact snapshot. Regenerate and review them if inputs change.

Open reports/CommerceGuard-Direct.twbx. It connects directly to the packaged Hyper database. The companion CSV is for audit comparisons only. CommerceGuard.twbx contains the same workbook. It reads the Hyper table back and compares every row before replacing the workbook. Run the pipeline locally after input changes. Opening this file does not require publishing it. Keep the workbook private because it includes order-level data. See the desktop checklist for filter and Power Query verification. No desktop refresh is embedded in the workbook. The HTML dashboard operates independently.

## Executive Tableau dashboard

Open `reports/CommerceGuard-Executive.twbx` locally. The pipeline rebuilds the executive, compact and direct workbooks. To refresh just the executive version from the current exports, run `.venv/bin/python executive.py`.

The four KPI cards show the full snapshot. Select a purchase month to inspect priority bands, absolute payment differences and ranked orders. Clear the selection to return to all 3,420 cases. The seller panel uses an independent Hyper table and stays on the full period. It ranks the six highest late delivery percentages among sellers with at least 50 dated deliveries. Parentheses show the number of qualifying deliveries. Seller IDs are abbreviated. Orders shared across sellers can contribute to multiple rates.

Priority bands are descriptive review rules. High starts at 60 points, medium spans 35–59 and standard covers lower scores. These are analyst-selected thresholds. They do not estimate fraud probabilities. The financial chart sums absolute differences over R$0.01. A missing payment contributes no amount because its value is unknown. The order label gives global rank, abbreviated ID and signed difference in BRL. A dash indicates no gap over tolerance. Use the local web dashboard to search the ID prefix and inspect the evidence.
