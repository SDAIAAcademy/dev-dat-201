# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["duckdb>=2.0", "numpy>=2"]
# ///
# %% [markdown]
# # Lab 3.1 · Declare the grain and catch a fan-out
#
# Day 3 · Session 1 (Grain, facts and dimensions) · 25 min · an addition to the entry's lab
# lines · AI-tutor: an assistant may explain, it does not write your code.
#
# Before any model is written, say what one row of the fact means. Then join the order lines to
# supplier costs the way the legacy report did, prove with a reconciliation that the join
# multiplied rows, and fix it: the primary supplier's cost valid on the order date.
#
# **Tasks**
# - [ ] 1 · Write the grain and the columns that identify a row (4 min)
# - [ ] 2 · Join lines to every supplier cost and reconcile counts (6 min)
# - [ ] 3 · Fix the join with the primary supplier and the order date (9 min)
# - [ ] 4 · Compare the margin from today's price list with the dated cost (6 min)
# - [ ] ✱ Stretch · Find the item that gained a second supplier in March and show what the naive join does to that month

# %%
import os, sys, subprocess
from pathlib import Path

IN_COLAB = "google.colab" in sys.modules
if IN_COLAB:
    REPO_URL = "https://github.com/SDAIAAcademy/dev-dat-201.git"
    if not Path("/content/dev-dat-201").exists():
        subprocess.run(["git", "clone", "-q", REPO_URL, "/content/dev-dat-201"], check=True)
    os.chdir("/content/dev-dat-201/labs")
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-r", "requirements-colab.txt"], check=True)
else:
    while not Path("_tools").exists() and Path.cwd() != Path.cwd().parent:
        os.chdir("..")  # solutions/ notebooks run from labs/
sys.path.insert(0, os.getcwd())

import mde, ref

con = mde.connect()
ref.latest_order_lines(con)   # order_lines: the latest version of each line (Lab 1.3)
ref.masters(con)              # items, with each item's primary_supplier
ref.load_cost_history(con)    # cost_history: type 2, every supplier of every item (Lab 2.2)
con.sql("CREATE OR REPLACE VIEW lines AS SELECT *, round(qty * unit_price * (100 - discount_pct) * 0.01, 2) AS net_revenue FROM order_lines WHERE status = 'completed'")
for t in ["lines", "items", "cost_history"]:
    print(f"{t:13}", mde.one(con, f"SELECT count(*) FROM {t}")[0], "rows")

# %% [markdown]
# ## 1 · The grain
#
# One sentence: what does one row of the margin fact stand for? Then the list of columns whose
# values identify exactly one row.

# %%
# ✏️ Exercise: GRAIN (a sentence) and KEY (the identifying columns of lines, sorted)
def grain() -> tuple[str, list[str]]:
    # BEGIN SOLUTION
    return ("One row per order line, in its latest version, with the cost valid on its order date.",
            ["line_no", "order_id"])
    # END SOLUTION


# %%
try:
    GRAIN, KEY = grain()
    print(GRAIN)
    dup = mde.one(con, f"SELECT count(*) - count(DISTINCT ({', '.join(KEY)})) FROM lines")[0]
    print("rows that share a key:", dup)
    mde.check("lab31_key", sorted(KEY))
except NotImplementedError:
    print("exercise not done yet")
    KEY = ["order_id", "line_no"]


# %% [markdown]
# ## 2 · The legacy join
#
# The legacy report joined each line to the cost of its item, `ON item_code`, using every
# supplier's current cost. Build that as `naive` and reconcile it with `lines`: rows, distinct
# keys and revenue. A join that keeps the grain changes none of them.

# %%
con.sql("""CREATE OR REPLACE TABLE naive AS
           SELECT l.*, c.supplier_code, c.unit_cost
           FROM lines l JOIN cost_history c ON c.item_code = l.item_code AND c.is_current""")


# %%
# ✏️ Exercise: reconcile(relation) -> (rows, distinct keys, revenue) of a relation with the columns of lines
def reconcile(relation: str) -> tuple:
    # BEGIN SOLUTION
    return mde.one(con, f"SELECT count(*), count(DISTINCT (order_id, line_no)), sum(net_revenue) FROM {relation}")
    # END SOLUTION


# %%
try:
    base, joined = reconcile("lines"), reconcile("naive")
    print("lines:", base, "\nnaive:", joined)
    mde.check("lab31_naive", [base, joined])
except NotImplementedError:
    print("exercise not done yet")

# %% [markdown]
# ## 3 · The right join
#
# Each line takes the cost of its item's **primary** supplier, in the version valid on the order
# date: `valid_from <= order_date` and (`valid_to` is null or `order_date < valid_to`). Create
# `fact` with `unit_cost` and `margin = net_revenue - qty * unit_cost`, and reconcile it.

# %%
# ✏️ Exercise: create the table fact
def build_fact():
    # BEGIN SOLUTION
    con.sql("""
        CREATE OR REPLACE TABLE fact AS
        SELECT l.*, i.primary_supplier AS supplier_code, c.unit_cost,
               l.net_revenue - l.qty * c.unit_cost AS margin
        FROM lines l
        JOIN items i USING (item_code)
        LEFT JOIN cost_history c
          ON c.item_code = l.item_code AND c.supplier_code = i.primary_supplier
         AND c.valid_from <= l.order_date AND (c.valid_to IS NULL OR l.order_date < c.valid_to)""")
    # END SOLUTION


# %%
try:
    build_fact()
    f = reconcile("fact")
    missing = mde.one(con, "SELECT count(*) FROM fact WHERE unit_cost IS NULL")[0]
    total = mde.one(con, "SELECT sum(margin) FROM fact")[0]
    print("fact:", f, "| lines without a cost:", missing, "| total margin:", total)
    assert f == base, "the fact does not reconcile with the lines"
    mde.check("lab31_fact", [f, missing, total])
except NotImplementedError:
    print("exercise not done yet")

# %% [markdown]
# ## 4 · Today's price list against the dated cost
#
# The legacy report also used today's cost (the current version) for every month. Compare the
# monthly margin both ways on the primary supplier.

# %%
# ✏️ Exercise: [(month, margin with today's cost, margin with the dated cost)] sorted by month
def compare() -> list[tuple]:
    # BEGIN SOLUTION
    return con.sql("""
        SELECT strftime(f.order_date, '%Y-%m') AS month,
               sum(f.net_revenue - f.qty * c.unit_cost) AS margin_today, sum(f.margin) AS margin_dated
        FROM fact f JOIN cost_history c
          ON c.item_code = f.item_code AND c.supplier_code = f.supplier_code AND c.is_current
        GROUP BY month ORDER BY month""").fetchall()
    # END SOLUTION


# %%
try:
    cmp = compare()
    for m, today, dated in cmp:
        print(m, "today's cost:", today, "| dated cost:", dated, "| difference:", today - dated)
    mde.check("lab31_compare", cmp)
except NotImplementedError:
    print("exercise not done yet")

# %% [markdown]
# ✏️ *Which way does today's price list move each month's margin, and why is the difference
# largest where it is?*
#
# ## Check yourself
#
# 1. A join kept the row count but changed the revenue. Is that possible?
# <details><summary>Answer</summary>Yes: an inner join that drops some lines and duplicates as many others keeps the
# count. Reconcile the distinct keys and a sum as well as the rows.</details>
#
# 2. Why the order date and not the date the line was loaded?
# <details><summary>Answer</summary>The cost of a sale is the cost when it was sold. A late-loaded line from January
# takes January's cost.</details>
#
# 3. Where does the rule "the primary supplier's cost" belong?
# <details><summary>Answer</summary>In the fact's model, written once, with the grain sentence beside it, and a test
# that fails if the fact stops reconciling with the lines.</details>
#
# **Carry forward:** in Lab 3.2 this join becomes the dbt model `fct_order_line`.

# %% [markdown]
# ## ✱ Stretch · The second supplier
#
# One item gained a second supplier in March. Find it in the cost history, then show how many
# rows the naive join gives its March lines against the lines themselves.

# %%
# ✏️ Stretch: second_supplier() -> (item_code, its March lines, naive rows for them)
def second_supplier():
    # BEGIN SOLUTION
    item = mde.one(con, """SELECT item_code FROM cost_history GROUP BY item_code
                           HAVING min(valid_from) FILTER (WHERE supplier_code <> (SELECT primary_supplier FROM items i WHERE i.item_code = cost_history.item_code)) >= TIMESTAMP '2026-03-01'""")[0]
    n_lines = mde.one(con, "SELECT count(*) FROM lines WHERE item_code = ? AND order_date >= DATE '2026-03-01'", [item])[0]
    n_naive = mde.one(con, "SELECT count(*) FROM naive WHERE item_code = ? AND order_date >= DATE '2026-03-01'", [item])[0]
    return item, n_lines, n_naive
    # END SOLUTION


# %%
try:
    print(second_supplier())
except NotImplementedError:
    print("stretch not done")

# %%
con.close()
