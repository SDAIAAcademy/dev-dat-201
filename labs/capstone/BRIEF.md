# Capstone brief: the margin mart, re-run and defended

The trading company has closed its second quarter (1 April to 30 June 2026). The finance lead wants
the monthly margin by branch for the quarter, from a pipeline the assessor can run again from a
clean checkout of your repository. You build it on your own, with any tools, AI assistants and
coding agents included, and defend it for ten minutes.

## The data

Everything is in `labs/capstone/raw/` and is synthetic. Some sources have changed shape since the
first quarter; read every file before you design anything.

| Path | What it is |
|---|---|
| `sales/sales_week_*.csv` | Weekly extracts of changed order lines from the sales system (semicolon-separated) |
| `returns/returns_*.csv` | Returns recorded by the returns desk, one file per month |
| `costs/cost_snapshot_*.csv` | The procurement system's full list of supplier item costs, effective from the date in the file name |
| `suppliers/supplier_changes.jsonl` | The supplier change feed: every change to a supplier record, numbered by `lsn` |
| `items.csv`, `item_changes.csv` | The item master and the changes made to it during the quarter |
| `customers.csv`, `customer_changes.csv` | The customer file and its changes |
| `../requests/erasure_request.txt` | A request approved by the data protection officer |

## The business rules

- An order line counts in its latest version (by `changed_at`) and only when its status is completed.
- Net revenue of a line: `quantity × price × (100 − discount) / 100`, rounded half up to the cent.
- A return reduces the line's quantity, and so its revenue and cost, in the month of the **order**.
  A line returned in full still counts as a line, with zero revenue and zero cost.
- Cost: the unit cost of the item's **primary supplier valid on the order date**, from the latest
  cost snapshot effective on or before that date. A pair missing from a snapshot has no cost from
  that date until it reappears; a line without a cost is reported, never given one.
- A row that fails the type rules (dates are ISO `YYYY-MM-DD`; a price is a number) goes to
  quarantine with a reason; it is not repaired.
- `margin` is net revenue minus cost; `margin_pct` is margin as a percentage of net revenue, rounded
  half up to two decimals. In each mart row, `net_revenue` sums every counted line, `cost` sums the
  lines that have a cost, and `margin` is that row's `net_revenue` minus its `cost`: a line without
  a cost adds its revenue to `margin`, and `lines_without_cost` tells the reader how many such
  lines the row holds.
- Erasing a customer removes the customer, not the sales: their order lines stay in the figures,
  linked to no customer.
- The served layer holds no contact data and no customer code: customers appear by keyed
  pseudonym only, with the key outside the repository.

## What your repository contains

1. A pipeline that runs end to end with **one documented command** from a clean clone, in under
   fifteen minutes on a laptop: raw to staging, a tested star schema, and `mart_margin_monthly`
   (month, branch_code, lines, net_revenue, cost, margin, margin_pct, lines_without_cost).
2. Idempotent ingestion: a second run of every load changes nothing, shown in a run log.
   History kept as type 2 where the business needs the past (suppliers, item costs, items,
   customers).
3. Tests and documentation in the transformation project, and a contract in ODCS v3.2.0 for
   `mart_margin_monthly` and for the customer dimension, with every field classified, enforced in
   the build.
4. Orchestration as assets, with evidence of a failed run followed by a successful re-run, and the
   mart published to an open table format and read back by a second engine from the table's log.
5. The erasure request carried out, with an erasure record that holds no personal data, and a
   statement of what the pipeline does with the raw files.
6. A README with: the command, the run log, the figures, the machine every timing was measured on,
   which code an AI tool wrote and how you reviewed it, and what you would do next.

## Submission and defence

Submit the address of a public GitHub repository, one per participant, by the deadline your
trainer gives. Never commit a key, a token or a password. In the defence you talk for five minutes
and answer questions for five, including a live repair: the assessor injects a failure into your
pipeline and you recover it.

## How it is marked

| Criterion | Weight |
|---|---|
| Mart correct from a clean checkout | 25 |
| Idempotent ingestion with type 2 history | 20 |
| Tested, documented transformations and an enforced contract with classification | 20 |
| Orchestration, recovery and a second engine reading the snapshot | 20 |
| Defence: explanation, agent-written code reviewed, live repair | 15 |
