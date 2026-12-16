# Desktop acceptance checklist

The generated TWBX contains a direct connection to an embedded Hyper database, a CSV snapshot for audit checks and the workbook XML. Successful archive checks cannot prove Tableau compatibility. Open reports/CommerceGuard-Direct.twbx locally. Keep the workbook private.

1. Confirm Monthly cases uses Month and SUM(Cases), split by Result. Order priority uses Month, Order and SUM(Priority).
2. On Investigation select the March 2018 month header. Expect 676 cases across all results. Check that Order priority shows only that month. Clearing should restore 3,420 rows. If Tableau rejects the XML, extract Data/Cases.csv and recreate these two bar charts. Place them on a dashboard and add a filter action on select, using Month as the selected field and showing all values on clear.
3. In Excel open CommerceGuard.xlsx. Confirm the Overview shows 99,441 orders, 96,478 deliveries, 299 gaps and 3,420 cases. Click Review cases and return via the Overview tab. The Summary formulas should recalculate to 299 and 1. Check Queue priority bars and the chart. The workbook is a snapshot.
4. For refresh on this Mac, paste reports/Orders-local.pq into a blank query in the Advanced Editor. On another machine, create a Power Query text parameter ReportsFolder with the absolute reports directory, without a trailing slash. Paste Orders.pq into the Advanced Editor of a blank query. Load to a separate sheet. Check 99,441 rows, nullable dates and decimal values. Use the Day 5 pivot exercise to verify the refresh.

Record application version, observed counts and any repair messages before marking these checks passed.

## Independent checks completed

Run `.venv/bin/python -m unittest discover -s tests -p test_desktop_inputs.py` after generating local exports. The checks compare formulas and saved counts against numeric Excel rows, validate source types and pivot counts for Power Query, and compare Tableau membership and priority totals for each month. These checks passed on the pinned snapshot. Excel recalculation, execution of the M query and Tableau action behaviour still need native verification.
