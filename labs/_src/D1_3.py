# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["duckdb>=2.0", "numpy>=2"]
# ///
# %% [markdown]
# # Lab 1.3 · Query raw extracts with window functions (AI-off)
#
# Day 1 · Session 3 (Window functions and incremental predicates) · 45 min · entry lab, graded ·
# **AI-off**: no assistant, no generated SQL. Documentation pages are allowed.
#
# The finance lead wants ten figures she can trust. You start from the typed extracts (every
# version of every line, the re-sent copy included), keep the latest version of each line, find
# the late records and the changed statuses, and reproduce ten reference figures. This is a
# graded lab: your trainer marks your run and asks you to explain one step of your own code.
#
# **Tasks**
# - [ ] 1 · Count raw lines and re-sent copies (6 min)
# - [ ] 2 · Keep the latest version of each line with ROW_NUMBER (9 min)
# - [ ] 3 · Find late records and changed statuses (8 min)
# - [ ] 4 · Net revenue per month on the latest versions (8 min)
# - [ ] 5 · Rolling seven-day revenue and each customer's first order month (10 min)
# - [ ] 6 · Compare your three months with the legacy report (4 min)
# - [ ] ✱ Stretch · Write the predicate the weekly load should use, and show that it picks up every late record a predicate on order date misses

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
ref.clean_order_lines(con)  # the supplied starting state: typed, checked, every version kept
con.sql("DESCRIBE clean_order_lines").show()
FIG = {}  # the ten figures

# %% [markdown]
# ## 1 · How many rows, and how many are copies?
#
# Figure 1: the number of rows in `clean_order_lines`. Figure 2: the rows that are exact copies
# of another row's version of the same line, the same `order_id`, `line_no` and `updated_at`
# delivered again. Count every copy beyond the first.

# %%
# ✏️ Exercise: figures 1 and 2
def fig_1_2(con):
    # BEGIN SOLUTION
    rows = mde.one(con, "SELECT count(*) FROM clean_order_lines")[0]
    versions = mde.one(con, "SELECT count(*) FROM (SELECT DISTINCT order_id, line_no, updated_at FROM clean_order_lines)")[0]
    return rows, rows - versions
    # END SOLUTION


# %%
try:
    FIG[1], FIG[2] = fig_1_2(con)
    mde.check("lab13_fig_1_2", [FIG[1], FIG[2]])
except NotImplementedError:
    print("exercise not done yet")

# %% [markdown]
# ## 2 · One row per line: the latest version
#
# `ROW_NUMBER() OVER (PARTITION BY ... ORDER BY ...)` numbers the versions of each line. Keep
# number 1: the latest `updated_at`, and for a tie the latest `extracted_at`. Create the table
# `latest`. Figure 3 is its row count.

# %%
# ✏️ Exercise: create the table latest (one row per order_id, line_no)
def make_latest(con):
    # BEGIN SOLUTION
    con.sql("""
        CREATE OR REPLACE TABLE latest AS
        SELECT * EXCLUDE (rn) FROM (
            SELECT *, row_number() OVER (PARTITION BY order_id, line_no
                                         ORDER BY updated_at DESC, extracted_at DESC) AS rn
            FROM clean_order_lines)
        WHERE rn = 1""")
    # END SOLUTION


# %%
done = True
try:
    make_latest(con)
except NotImplementedError:
    done = False
    print("exercise not done yet: using the reference table to continue")
    ref.latest_order_lines(con)
    con.sql("CREATE OR REPLACE TABLE latest AS SELECT * FROM order_lines")
FIG[3] = mde.one(con, "SELECT count(*) FROM latest")[0]
assert FIG[3] == mde.one(con, "SELECT count(DISTINCT (order_id, line_no)) FROM latest")[0], "latest has more than one row for a line"
if done:
    mde.check("lab13_fig_3", FIG[3])

# %% [markdown]
# ## 3 · Late records and changed statuses
#
# Figure 4: late lines, whose **first** version was recorded (`updated_at`) more than seven days
# after their order date. Figure 5: lines whose status changed after they first arrived (more
# than one distinct status across their versions).

# %%
# ✏️ Exercise: figures 4 and 5
def fig_4_5(con):
    # BEGIN SOLUTION
    late = mde.one(con, """
        SELECT count(*) FROM (
            SELECT order_id, line_no, min(order_date) AS order_date, min(updated_at) AS first_recorded
            FROM clean_order_lines GROUP BY order_id, line_no)
        WHERE first_recorded > order_date + INTERVAL 7 DAY""")[0]
    changed = mde.one(con, """
        SELECT count(*) FROM (
            SELECT order_id, line_no FROM clean_order_lines
            GROUP BY order_id, line_no HAVING count(DISTINCT status) > 1)""")[0]
    return late, changed
    # END SOLUTION


# %%
try:
    FIG[4], FIG[5] = fig_4_5(con)
    mde.check("lab13_fig_4_5", [FIG[4], FIG[5]])
except NotImplementedError:
    print("exercise not done yet")

# %% [markdown]
# ## 4 · Net revenue per month
#
# Figures 6, 7 and 8: net revenue of **completed** lines in January, February and March 2026,
# by order date, on `latest`. Net revenue of a line is
# `round(qty * unit_price * (100 - discount_pct) * 0.01, 2)`.

# %%
# ✏️ Exercise: [(month 'YYYY-MM', net revenue)] for the three months, in order
def monthly(con):
    # BEGIN SOLUTION
    return con.sql("""
        SELECT strftime(order_date, '%Y-%m') AS month,
               sum(round(qty * unit_price * (100 - discount_pct) * 0.01, 2)) AS net_revenue
        FROM latest WHERE status = 'completed'
        GROUP BY month ORDER BY month""").fetchall()
    # END SOLUTION


# %%
try:
    m = monthly(con)
    FIG[6], FIG[7], FIG[8] = [v for _, v in m]
    mde.check("lab13_fig_6_7_8", m)
except NotImplementedError:
    print("exercise not done yet")

# %% [markdown]
# ## 5 · A rolling figure and a first-order figure
#
# Figure 9: the highest seven-day rolling net revenue of completed lines, over daily totals
# (a frame of the day and the six days before it, by date, not by row). Figure 10: the number
# of customers whose first order date, over all their lines in `latest`, falls in February 2026.

# %%
# ✏️ Exercise: figures 9 and 10
def fig_9_10(con):
    # BEGIN SOLUTION
    peak = mde.one(con, """
        WITH daily AS (
            SELECT order_date, sum(round(qty * unit_price * (100 - discount_pct) * 0.01, 2)) AS rev
            FROM latest WHERE status = 'completed' GROUP BY order_date)
        SELECT max(r7) FROM (
            SELECT sum(rev) OVER (ORDER BY order_date RANGE BETWEEN INTERVAL 6 DAY PRECEDING AND CURRENT ROW) AS r7
            FROM daily)""")[0]
    firsts = mde.one(con, """
        SELECT count(*) FROM (
            SELECT DISTINCT customer_code,
                   first_value(order_date) OVER (PARTITION BY customer_code ORDER BY order_date) AS first_order
            FROM latest)
        WHERE strftime(first_order, '%Y-%m') = '2026-02'""")[0]
    return peak, firsts
    # END SOLUTION


# %%
try:
    FIG[9], FIG[10] = fig_9_10(con)
    mde.check("lab13_fig_9_10", [FIG[9], FIG[10]])
except NotImplementedError:
    print("exercise not done yet")
for k in sorted(FIG):
    print(f"figure {k:2}: {FIG[k]}")

# %% [markdown]
# ## 6 · Against the legacy report
#
# The old spreadsheet summed every row of every extract, cut the months on the extract date and
# took costs from today's price list. Put its revenue beside yours.

# %%
con.sql(f"""
    SELECT l.month, CAST(l.revenue AS DECIMAL(18, 2)) AS legacy_revenue, m.net_revenue AS your_revenue,
           CAST(l.revenue AS DECIMAL(18, 2)) - m.net_revenue AS difference
    FROM read_csv('{(mde.DATA / 'legacy_margin_report.csv').as_posix()}', all_varchar = true) l
    JOIN (SELECT strftime(order_date, '%Y-%m') AS month,
                 sum(round(qty * unit_price * (100 - discount_pct) * 0.01, 2)) AS net_revenue
          FROM latest WHERE status = 'completed' GROUP BY month) m USING (month)
    ORDER BY month""").show()

# %% [markdown]
# Write one sentence per month: which planted problem explains most of the difference?
#
# ✏️ *Your notes here.*
#
# ## Check yourself
#
# 1. Why `ROW_NUMBER` and not `RANK` to keep the latest version?
# <details><summary>Answer</summary>`RANK` gives tied rows the same number, so two copies of the latest version would
# both be kept. `ROW_NUMBER` keeps exactly one, and the tie-break column decides which.</details>
#
# 2. The weekly load selects `WHERE order_date > last_load_date`. Which lines will it never see?
# <details><summary>Answer</summary>Late lines and status changes: their order date is old but they changed after the last
# load. The predicate must be on the change time (`updated_at`), not the business date.</details>
#
# 3. Your rolling frame is `RANGE ... INTERVAL 6 DAY`. What would `ROWS 6 PRECEDING` get wrong?
# <details><summary>Answer</summary>A day with no sales has no row, so six rows can span more than seven days.</details>
#
# **Carry forward:** the same logic becomes the staging model `stg_order_lines` on Day 3.

# %%
con.close()
