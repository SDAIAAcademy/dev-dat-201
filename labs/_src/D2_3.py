# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["duckdb>=2.0", "numpy>=2", "polars>=1.30", "pyarrow>=26"]
# ///
# %% [markdown]
# # Lab 2.3 · Measure two engines at three sizes
#
# Day 2 · Session 3 (Single node first, distributed when measured) · 30 min · an addition to the
# entry's lab lines · AI-tutor: an assistant may explain, it does not write your code.
#
# Before anyone proposes a cluster, measure. You run the margin aggregation (lines joined to the
# item's primary supplier and that supplier's current cost, summed by month and branch) on two
# single-node engines, DuckDB and Polars, at one, four and sixteen times the quarter's lines.
# Every timing depends on your machine: the notebook writes the machine beside the numbers.
# Set `DD201_QUICK=1` on a slow machine to use one, two and four times.
#
# **Tasks**
# - [ ] 1 · Build the scaled inputs (5 min)
# - [ ] 2 · Time the aggregation on DuckDB at each size (8 min)
# - [ ] 3 · Time it on Polars at each size (7 min)
# - [ ] 4 · Tabulate time against rows (5 min)
# - [ ] 5 · Write the threshold you would watch, with your machine noted (5 min)
# - [ ] ✱ Stretch · Repeat the largest size with a low memory limit for DuckDB and see whether it spills to disk or fails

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

import platform, time
import duckdb
import polars as pl
import mde, ref

W = mde.work("lab23")
SIZES = mde.pick([1, 4, 16], [1, 2, 4])
con = mde.connect()
ref.latest_order_lines(con)
ref.masters(con)
ref.load_cost_history(con)
con.sql(f"COPY (SELECT item_code, primary_supplier FROM items ORDER BY item_code) TO '{(W / 'items.parquet').as_posix()}' (FORMAT parquet)")
con.sql(f"""COPY (SELECT supplier_code, item_code, unit_cost FROM cost_history WHERE is_current ORDER BY ALL)
            TO '{(W / 'costs.parquet').as_posix()}' (FORMAT parquet)""")
base_rows = mde.one(con, "SELECT count(*) FROM order_lines WHERE status = 'completed'")[0]
print("sizes:", SIZES, "| completed lines at size 1:", base_rows)

# %% [markdown]
# ## 1 · Scaled inputs
#
# Write `lines_x{k}.parquet` for each size `k`: the completed lines repeated `k` times, each copy
# with its own `order_id` (add a suffix such as `-c2`) so that the copies are distinct lines.
# Keep the columns `order_id, line_no, order_date, branch_code, item_code, qty, unit_price, discount_pct`.

# %%
# ✏️ Exercise: scale(k) -> path of the Parquet file with k copies of the completed lines
def scale(k: int) -> Path:
    # BEGIN SOLUTION
    path = W / f"lines_x{k}.parquet"
    con.sql(f"""
        COPY (SELECT order_id || '-c' || c AS order_id, line_no, order_date, branch_code, item_code,
                     qty, unit_price, discount_pct
              FROM order_lines, range(1, {k} + 1) r(c)
              WHERE status = 'completed')
        TO '{path.as_posix()}' (FORMAT parquet)""")
    return path
    # END SOLUTION


# %%
try:
    inputs = {k: scale(k) for k in SIZES}
except NotImplementedError:
    print("exercise not done yet: writing the reference inputs to continue")
    inputs = {}
    for k in SIZES:
        inputs[k] = W / f"lines_x{k}.parquet"
        con.sql(f"COPY (SELECT order_id || '-c' || c AS order_id, line_no, order_date, branch_code, item_code, qty, unit_price, discount_pct FROM order_lines, range(1, {k} + 1) r(c) WHERE status = 'completed') TO '{inputs[k].as_posix()}' (FORMAT parquet)")
for k, p in inputs.items():
    print(f"x{k:<3} {mde.one(con, f'SELECT count(*) FROM read_parquet(?)', [p.as_posix()])[0]:>9,} rows  {p.stat().st_size / 1e6:6.2f} MB")

# %% [markdown]
# ## 2 · DuckDB
#
# Write the aggregation as SQL over the three Parquet files: per month (`'YYYY-MM'` of the order
# date) and branch, the net revenue `round(qty * unit_price * (100 - discount_pct) * 0.01, 2)` and
# the margin, net revenue minus `qty * unit_cost` of the item's primary supplier. Return the rows
# sorted by month and branch, each value rounded to two decimals as a float.

# %%
ITEMS, COSTS = (W / "items.parquet").as_posix(), (W / "costs.parquet").as_posix()
DB = duckdb.connect()  # one DuckDB connection, opened once, as Polars needs none


# %%
# ✏️ Exercise: duck_margin(path) -> [(month, branch, revenue, margin)] sorted
def duck_margin(path: Path) -> list[tuple]:
    # BEGIN SOLUTION
    rows = DB.sql(f"""
        WITH l AS (
            SELECT l.*, round(qty * unit_price * (100 - discount_pct) * 0.01, 2) AS net_revenue, c.unit_cost
            FROM read_parquet('{path.as_posix()}') l
            JOIN read_parquet('{ITEMS}') i USING (item_code)
            JOIN read_parquet('{COSTS}') c ON c.item_code = l.item_code AND c.supplier_code = i.primary_supplier)
        SELECT strftime(order_date, '%Y-%m') AS month, branch_code,
               round(sum(net_revenue), 2)::DOUBLE, round(sum(net_revenue - qty * unit_cost), 2)::DOUBLE
        FROM l GROUP BY ALL ORDER BY ALL""").fetchall()
    return rows
    # END SOLUTION


# %% [markdown]
# ## 3 · Polars
#
# The same aggregation with the Polars lazy API: `pl.scan_parquet`, `join`, `with_columns`,
# `group_by`, `agg`, `sort`, then `collect`. Return the same shape as DuckDB, with the same
# figures to the cent: round each line's revenue half up before summing, as SQL `round` does.
# Whole cents in integers are the simplest way to be exact.

# %%
# ✏️ Exercise: polars_margin(path) -> [(month, branch, revenue, margin)] sorted
def polars_margin(path: Path) -> list[tuple]:
    # BEGIN SOLUTION
    lines = pl.scan_parquet(path)
    items = pl.scan_parquet(ITEMS)
    costs = pl.scan_parquet(COSTS)
    cents = lambda c: (pl.col(c) * 100).cast(pl.Int64)  # money as whole cents: exact integers
    # qty * price * (100 - discount) is in hundredths of a cent; + 50 then // 100 rounds half up, as SQL round does
    net = (pl.col("qty") * cents("unit_price") * (100 - pl.col("discount_pct")) + 50) // 100
    out = (lines.join(items, on="item_code")
           .join(costs, left_on=["item_code", "primary_supplier"], right_on=["item_code", "supplier_code"])
           .with_columns(net_cents=net, month=pl.col("order_date").dt.strftime("%Y-%m"))
           .with_columns(margin_cents=pl.col("net_cents") - pl.col("qty") * cents("unit_cost"))
           .group_by("month", "branch_code")
           .agg(pl.col("net_cents").sum(), pl.col("margin_cents").sum())
           .sort("month", "branch_code")
           .collect())
    return [(m, b, r / 100, g / 100) for m, b, r, g in out.iter_rows()]
    # END SOLUTION


# %%
done = True
try:
    d1, p1 = duck_margin(inputs[SIZES[0]]), polars_margin(inputs[SIZES[0]])
    print("engines agree at size 1:", d1 == p1)
    for row in d1[:3]:
        print(row)
    assert d1 == p1, "the two engines disagree: compare the rounding of each line"
except NotImplementedError:
    done = False
    print("exercise not done yet")
if done:
    mde.check("lab23_margin_x1", d1)

# %% [markdown]
# ## 4 · Time against rows
#
# Best of three runs for each engine and size (the first run warms the file cache).

# %%
def best_of(fn, path, n=3):
    times = []
    for _ in range(n):
        t = time.perf_counter()
        fn(path)
        times.append(time.perf_counter() - t)
    return min(times)


MACHINE = f"{platform.system()} {platform.machine()}, {os.cpu_count()} logical CPUs, Python {platform.python_version()}"
results = []
if done:
    for k, p in inputs.items():
        rows = mde.one(con, "SELECT count(*) FROM read_parquet(?)", [p.as_posix()])[0]
        results.append((k, rows, round(best_of(duck_margin, p) * 1000, 1), round(best_of(polars_margin, p) * 1000, 1)))
    print("measured on:", MACHINE)
    print(f"{'size':>5} {'rows':>10} {'DuckDB ms':>10} {'Polars ms':>10}")
    for k, rows, d, q in results:
        print(f"x{k:<4} {rows:>10,} {d:>10} {q:>10}")
    (W / "timings.json").write_text(__import__("json").dumps({"machine": MACHINE, "results": results}, indent=1), encoding="utf-8")

# %% [markdown]
# ## 5 · Your threshold
#
# ✏️ *From your table: how does time grow with rows? At what size, or which other evidence
# (memory, a deadline, concurrent users, data that no longer fits on one disk), would you start
# measuring a distributed engine? Write the machine next to your numbers.*
#
# ## Check yourself
#
# 1. Your colleague measured 40 ms on a laptop and you measured 25 ms on Colab. Which engine is
#    faster?
# <details><summary>Answer</summary>Neither comparison says: the machines differ. Compare engines on one machine and
# report ratios, with the machine noted.</details>
#
# 2. Why does time grow less than in proportion to rows at small sizes?
# <details><summary>Answer</summary>A fixed cost (starting the query, reading file footers, planning) dominates at
# small sizes; only when the scan dominates does time grow roughly with the rows.</details>
#
# 3. What evidence would justify a distributed engine for this company?
# <details><summary>Answer</summary>Data that does not fit one machine's disk or memory even when spilled, a run time
# that misses its deadline after tuning, or many concurrent heavy users. A quarter of sales lines
# is far from all three.</details>
#
# **Carry forward:** the capstone README states the machine beside every run time.

# %% [markdown]
# ## ✱ Stretch · A memory limit
#
# Run the DuckDB query at the largest size with `SET memory_limit = '64MB'` and a
# `temp_directory` in the work folder. Does it finish, spill or fail?

# %%
# ✏️ Stretch: run the largest size under a memory limit and report what happened
def limited(path: Path) -> str:
    # BEGIN SOLUTION
    db = duckdb.connect()
    db.sql(f"SET memory_limit = '64MB'; SET temp_directory = '{(W / 'spill').as_posix()}'")
    try:
        db.sql(f"SELECT order_id, count(*) FROM read_parquet('{path.as_posix()}') GROUP BY order_id").fetchall()
        spilled = (W / "spill").exists() and any((W / "spill").iterdir())
        return "finished" + (", spilled to disk" if spilled else ", no spill needed")
    except duckdb.OutOfMemoryException as e:
        return "failed: " + str(e).splitlines()[0][:100]
    finally:
        db.close()
    # END SOLUTION


# %%
try:
    print(limited(inputs[SIZES[-1]]))
except NotImplementedError:
    print("stretch not done")

# %%
DB.close()
con.close()
