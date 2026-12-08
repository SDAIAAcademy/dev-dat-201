# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["duckdb>=2.0", "numpy>=2"]
# ///
# %% [markdown]
# # Lab 1.1 · Place the workloads, then read the extracts in place
#
# Day 1 · Session 1 (Transactional and analytical systems, and ELT) · 30 min · an addition to the
# entry's lab lines · **AI-tutor**: an assistant may explain an error or an idea; it does not write your SQL.
#
# The trading company's finance lead does not trust the monthly margin report. Before you fix
# anything, you place the company's workloads on the platform that fits each, and you read the
# raw weekly sales extracts where they lie, without loading them anywhere.
#
# **Tasks**
# - [ ] 1 · Read the case brief and the eight workloads (4 min)
# - [ ] 2 · Place each workload and write a one-line reason (10 min)
# - [ ] 3 · Query the extracts in place: rows and columns per file (10 min)
# - [ ] 4 · Note two things in the raw data that would mislead a report (6 min)
# - [ ] ✱ Stretch · Find the extract whose header differs from the others and say what changed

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

import mde

mde.ensure_data()
con = mde.connect()
print("sources:", sorted(p.name for p in mde.RAW.iterdir()))

# %% [markdown]
# ## 1 · The case brief
#
# The trading company is a wholesale distributor of commercial kitchen and catering supplies:
# three branches (BR-1 to BR-3), about 400 customers (restaurants, cafes, hotel kitchens, shops,
# caterers; some are sole traders), 150 items from 30 suppliers. Its sales system exports the
# order lines it changed each week as a CSV file. Procurement runs a supplier API and a database
# whose cost changes arrive as a change feed. Every code is invented; no person is named.
#
# The eight workloads:
#
# | # | Workload |
# |---|---|
# | 1 | A branch clerk enters an order and reserves stock while the customer waits |
# | 2 | Finance compares margin by branch and item category over the last three years |
# | 3 | Every weekly extract, API response and feed file is kept exactly as delivered, for audit and replay |
# | 4 | Analysts query the same governed tables with SQL and with Python, and read last month's version of a table |
# | 5 | At order entry the system reads a customer's open balance and blocks the order above the credit limit |
# | 6 | Branch managers open a dashboard of yesterday's revenue each morning |
# | 7 | Scanned delivery notes and photos of damaged goods are stored for later analysis |
# | 8 | A demand model trains on two years of order lines while finance queries the same tables |

# %% [markdown]
# ## 2 · Place each workload
#
# Use one of `transactional`, `warehouse`, `lake`, `lakehouse`. Write your reason in the
# comment: the property of the workload that decided it (many small writes, history and joins,
# raw files of any shape, many engines on one governed copy).

# %%
# ✏️ Exercise: a platform for each workload, 1 to 8
def placement() -> dict[int, str]:
    # BEGIN SOLUTION
    return {
        1: "transactional",  # many small writes that must commit at once
        2: "warehouse",      # history, joins and aggregates over cleaned tables
        3: "lake",           # raw files of any shape, kept as delivered
        4: "lakehouse",      # several engines and versions over one governed copy
        5: "transactional",  # read and update one customer's balance in one transaction
        6: "warehouse",      # a served aggregate refreshed on a schedule
        7: "lake",           # unstructured files, no schema yet
        8: "lakehouse",      # training and SQL reads on the same tables
    }
    # END SOLUTION


# %%
# Check: PASS or "not yet"; it does not tell you which one differs
try:
    p = placement()
    mde.check("lab11_placement", [p[i] for i in range(1, 9)])
except NotImplementedError:
    print("exercise not done yet: the cells below do not depend on it")

# %% [markdown]
# ## 3 · Read the extracts where they lie
#
# A single-node analytical engine reads CSV files in place: no loading, no server. Return one
# row per file with its number of data rows, ordered by file name. Read every column as text
# (`all_varchar`), match columns by name (`union_by_name`), and ask for the file name
# (`filename`). Paths: `mde.raw_glob()` is the pattern of the weekly extracts.

# %%
print(mde.raw_glob().split("/")[-2:])


# %%
# ✏️ Exercise: [(file name, rows), ...] ordered by file name
def rows_per_file(con):
    # BEGIN SOLUTION
    return con.sql(f"""
        SELECT regexp_extract(filename, '[^/\\\\]+$') AS file, count(*) AS rows
        FROM read_csv('{mde.raw_glob()}', all_varchar = true, union_by_name = true, filename = true)
        GROUP BY ALL ORDER BY file""").fetchall()
    # END SOLUTION


# %%
try:
    per_file = rows_per_file(con)
    mde.check("lab11_rows_per_file", per_file)
    for f, n in per_file:
        print(f"{f:32} {n:6}")
except NotImplementedError:
    print("exercise not done yet")

# %% [markdown]
# Now the columns. `DESCRIBE` on one file shows the names and the types the engine guessed.

# %%
con.sql(f"DESCRIBE SELECT * FROM read_csv('{(mde.RAW / 'orders' / 'extract_2026-01-08.csv').as_posix()}')").show()

# %% [markdown]
# ## 4 · What would mislead a report?
#
# Look at one order line across all extracts. Pick any line that appears more than once and
# print every row of it with the file it came from.

# %%
con.sql(f"""
    WITH r AS (SELECT * FROM read_csv('{mde.raw_glob()}', all_varchar = true, union_by_name = true, filename = true))
    SELECT regexp_extract(filename, '[^/\\\\]+$') AS file, order_id, line_no, order_date, status, updated_at
    FROM r WHERE (order_id, line_no) IN (
        SELECT (order_id, line_no) FROM r GROUP BY ALL HAVING count(*) > 1 ORDER BY 1 LIMIT 2)
    ORDER BY order_id, line_no, file""").show()

# %% [markdown]
# Write two sentences: what would a report that sums every row of every extract get wrong?
#
# ✏️ *Your notes here.*
#
# ## Check yourself
#
# 1. Workload 5 and workload 6 both read customer and sales data. Why do they belong on
#    different platforms?
# <details><summary>Answer</summary>Workload 5 reads and changes one customer's balance while an order waits: a short
# transaction that must be consistent now. Workload 6 aggregates a whole day for many readers and
# can be a little stale: an analytical read.</details>
#
# 2. You queried the CSV files without loading them. Which step of extract, load, transform did
# you skip, and what does that cost when the query runs every hour?
# <details><summary>Answer</summary>The load: every query parses the text files again. For one exploration that is fine;
# for a repeated query, load once into columnar storage.</details>
#
# 3. The same order line appears in several extracts. Is that a defect of the extract?
# <details><summary>Answer</summary>Not by itself: a weekly extract of changed lines repeats a line whenever it changes. A
# copy of a whole extract delivered twice is the defect.</details>
#
# **Carry forward:** nothing; Lab 1.2 starts from the same raw files.

# %%
con.close()
