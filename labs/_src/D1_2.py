# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["duckdb>=2.0", "numpy>=2"]
# ///
# %% [markdown]
# # Lab 1.2 · Build the three zones and quarantine bad rows
#
# Day 1 · Session 2 (Raw, cleaned and served zones) · 30 min · an addition to the entry's lab
# lines · **AI-tutor**: an assistant may explain; it does not write your code.
#
# Raw stays exactly as delivered. Cleaned is typed and checked, and every row that fails a type
# or a rule goes to quarantine with its reason, never silently away. Served is what a person
# reads. You build the three in one DuckDB database and trace one served figure back to its rows.
#
# **Tasks**
# - [ ] 1 · Create the raw zone as a view over the files (5 min)
# - [ ] 2 · Type every column and count what fails (8 min)
# - [ ] 3 · Route failing rows to quarantine with a reason (7 min)
# - [ ] 4 · Serve daily revenue and trace one day back to its rows (10 min)
# - [ ] ✱ Stretch · Add a rule that quarantines a line with a discount above 50 percent and count what it catches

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

mde.ensure_data()
W = mde.work("lab12")
con = mde.connect(W / "zones.duckdb")
con.sql("CREATE SCHEMA IF NOT EXISTS raw; CREATE SCHEMA IF NOT EXISTS cleaned; CREATE SCHEMA IF NOT EXISTS served")
print("database:", mde.rel(W / "zones.duckdb"))

# %% [markdown]
# ## 1 · The raw zone
#
# A view, not a copy: the files stay the record of what was delivered. Every column is text,
# so nothing is lost or guessed on the way in. Keep the file name: it is the lineage.

# %%
# ✏️ Exercise: create the view raw.order_lines over every extract (text columns, by name, with the file name)
def create_raw(con):
    # BEGIN SOLUTION
    con.sql(f"""
        CREATE OR REPLACE VIEW raw.order_lines AS
        SELECT * REPLACE (regexp_extract(filename, '[^/\\\\]+$') AS filename)
        FROM read_csv('{mde.raw_glob()}', all_varchar = true, union_by_name = true, filename = true)""")
    # END SOLUTION


# %%
done = True
try:
    create_raw(con)
except NotImplementedError:
    done = False
    print("exercise not done yet: using the reference raw view to continue")
    con.sql(f"CREATE OR REPLACE VIEW raw.order_lines AS SELECT * REPLACE (regexp_extract(filename, '[^/\\\\]+$') AS filename) FROM read_csv('{mde.raw_glob()}', all_varchar = true, union_by_name = true, filename = true)")
raw_rows = mde.one(con, "SELECT count(*) FROM raw.order_lines")[0]
if done:
    mde.check("lab12_raw_rows", raw_rows)
print("raw rows:", raw_rows)

# %% [markdown]
# ## 2 · Type every column
#
# `TRY_CAST` returns NULL where `CAST` would stop the whole query. Count, per column, how many
# values were present as text but failed to become their type.

# %%
con.sql("""
    CREATE OR REPLACE VIEW cleaned.typed AS
    SELECT filename, extract_id, TRY_CAST(extracted_at AS TIMESTAMP) AS extracted_at,
           order_id, TRY_CAST(line_no AS INTEGER) AS line_no, TRY_CAST(order_date AS DATE) AS order_date,
           branch_code, customer_code, item_code, TRY_CAST(qty AS INTEGER) AS qty,
           TRY_CAST(unit_price AS DECIMAL(12, 2)) AS unit_price, TRY_CAST(discount_pct AS INTEGER) AS discount_pct,
           status, TRY_CAST(updated_at AS TIMESTAMP) AS updated_at, channel,
           order_date AS order_date_text, qty AS qty_text
    FROM raw.order_lines""")


# %%
# ✏️ Exercise: [(column, failures)] for order_date, qty, unit_price, updated_at: present as text, NULL once typed
def type_failures(con):
    # BEGIN SOLUTION
    return con.sql("""
        SELECT 'order_date', count(*) FILTER (WHERE order_date IS NULL AND order_date_text IS NOT NULL) FROM cleaned.typed
        UNION ALL SELECT 'qty', count(*) FILTER (WHERE qty IS NULL AND qty_text IS NOT NULL) FROM cleaned.typed
        UNION ALL SELECT 'unit_price', count(*) FILTER (WHERE unit_price IS NULL) FROM cleaned.typed
        UNION ALL SELECT 'updated_at', count(*) FILTER (WHERE updated_at IS NULL) FROM cleaned.typed
        ORDER BY 1""").fetchall()
    # END SOLUTION


# %%
try:
    fails = type_failures(con)
    mde.check("lab12_type_failures", fails)
    print(fails)
except NotImplementedError:
    print("exercise not done yet")

# %% [markdown]
# ## 3 · Quarantine, with a reason
#
# Two rules: a date that is not a date, and a quantity that is not a positive whole number.
# A failing row goes to `cleaned.quarantine` with a `reason`; every other row goes to
# `cleaned.order_lines`. Nothing is dropped without a trace: the two tables add up to raw.

# %%
# ✏️ Exercise: create the tables cleaned.quarantine (typed columns plus reason) and cleaned.order_lines
def split_quarantine(con):
    # BEGIN SOLUTION
    con.sql("""
        CREATE OR REPLACE TABLE cleaned.quarantine AS
        SELECT * EXCLUDE (order_date_text, qty_text),
               CASE WHEN order_date IS NULL THEN 'order_date not a date'
                    ELSE 'qty not a positive integer' END AS reason
        FROM cleaned.typed WHERE order_date IS NULL OR qty IS NULL OR qty <= 0;
        CREATE OR REPLACE TABLE cleaned.order_lines AS
        SELECT * EXCLUDE (order_date_text, qty_text)
        FROM cleaned.typed WHERE NOT (order_date IS NULL OR qty IS NULL OR qty <= 0)""")
    # END SOLUTION


# %%
done = True
try:
    split_quarantine(con)
except NotImplementedError:
    done = False
    print("exercise not done yet: using the reference split to continue")
    con.sql("""CREATE OR REPLACE TABLE cleaned.quarantine AS SELECT * EXCLUDE (order_date_text, qty_text), CASE WHEN order_date IS NULL THEN 'order_date not a date' ELSE 'qty not a positive integer' END AS reason FROM cleaned.typed WHERE order_date IS NULL OR qty IS NULL OR qty <= 0;
               CREATE OR REPLACE TABLE cleaned.order_lines AS SELECT * EXCLUDE (order_date_text, qty_text) FROM cleaned.typed WHERE NOT (order_date IS NULL OR qty IS NULL OR qty <= 0)""")
q = con.sql("SELECT filename, order_id, line_no, reason FROM cleaned.quarantine ORDER BY order_id").fetchall()
kept = mde.one(con, "SELECT count(*) FROM cleaned.order_lines")[0]
assert kept + len(q) == raw_rows, "rows were lost between raw and cleaned"
if done:
    mde.check("lab12_quarantine", q)
print(kept, "rows cleaned,", len(q), "in quarantine:")
for row in q:
    print("  ", row)

# %% [markdown]
# ## 4 · Serve, then trace back
#
# Serve `served.daily_revenue`: one row per order date with the net revenue of completed lines,
# `qty * unit_price * (100 - discount_pct) * 0.01` rounded to two decimals per line. Then trace
# the figure of 10 February 2026 back to the rows and files it came from.

# %%
# ✏️ Exercise: create served.daily_revenue (order_date, net_revenue) from cleaned.order_lines
def serve(con):
    # BEGIN SOLUTION
    con.sql("""
        CREATE OR REPLACE TABLE served.daily_revenue AS
        SELECT order_date, sum(round(qty * unit_price * (100 - discount_pct) * 0.01, 2)) AS net_revenue
        FROM cleaned.order_lines WHERE status = 'completed'
        GROUP BY order_date ORDER BY order_date""")
    # END SOLUTION


# %%
done = True
try:
    serve(con)
except NotImplementedError:
    done = False
    print("exercise not done yet: using the reference served table to continue")
    con.sql("CREATE OR REPLACE TABLE served.daily_revenue AS SELECT order_date, sum(round(qty * unit_price * (100 - discount_pct) * 0.01, 2)) AS net_revenue FROM cleaned.order_lines WHERE status = 'completed' GROUP BY order_date ORDER BY order_date")
day = mde.one(con, "SELECT net_revenue FROM served.daily_revenue WHERE order_date = DATE '2026-02-10'")[0]
if done:
    mde.check("lab12_served_day", day)
print("served net revenue, 10 February 2026:", day)

# %%
con.sql("""
    SELECT filename, count(*) AS rows, count(DISTINCT (order_id, line_no)) AS distinct_lines
    FROM cleaned.order_lines WHERE order_date = DATE '2026-02-10' AND status = 'completed'
    GROUP BY filename ORDER BY filename""").show()

# %% [markdown]
# Read the trace: more rows than distinct lines, and some from a file whose name ends in `_r2`.
# The served figure is wrong, and the zones made that visible. Lab 1.3 fixes it with window
# functions.
#
# ## Check yourself
#
# 1. Why is the raw zone a view over the files and not a cleaned copy?
# <details><summary>Answer</summary>Raw is the evidence of what was delivered. Cleaning it in place destroys the
# ability to replay or to show a supplier what they sent.</details>
#
# 2. A colleague proposes `CAST` instead of `TRY_CAST` "so that bad data stops the pipeline".
# What do you lose?
# <details><summary>Answer</summary>One bad row stops every good row, and the error names a value, not the rows. With
# `TRY_CAST` and a quarantine the good rows flow and the bad ones are listed with a reason.</details>
#
# 3. The served figure for 10 February is too high. Which zone is wrong?
# <details><summary>Answer</summary>The cleaned zone's rules are incomplete: it types and checks rows but does not yet
# keep one version per order line. The served table only sums what cleaned gives it.</details>
#
# **Carry forward:** Lab 1.3 starts from the reference cleaned table (`ref.clean_order_lines`).

# %%
con.close()
