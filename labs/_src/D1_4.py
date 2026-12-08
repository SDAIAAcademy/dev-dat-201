# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["duckdb>=2.0", "numpy>=2"]
# ///
# %% [markdown]
# # Lab 1.4 · Partitioned Parquet: measure what a query reads
#
# Day 1 · Session 4 (Columnar files and partitioning) · 30 min · an addition to the entry's lab
# lines · AI-tutor: an assistant may explain, it does not write your code.
#
# The CSV extracts are row files: every query parses every byte. You write the cleaned lines to
# Parquet, a columnar format, partitioned by month, and measure how many files and bytes a
# one-month query touches and how long it takes. Timings depend on your machine: write yours
# down with the machine, and compare ratios, not seconds.
#
# **Tasks**
# - [ ] 1 · Write the cleaned zone to Parquet, partitioned by month (6 min)
# - [ ] 2 · Compare the size of the CSV and Parquet files (5 min)
# - [ ] 3 · Count the files a one-month query reads, with and without the partition (8 min)
# - [ ] 4 · Time the same query on CSV and Parquet three times each (8 min)
# - [ ] 5 · Record the results with your machine noted (3 min)
# - [ ] ✱ Stretch · Partition by branch instead and say which layout finance's monthly query prefers, with your numbers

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
import mde, ref

con = mde.connect()
ref.clean_order_lines(con)  # the supplied starting state
W = mde.work("lab14")
PART = W / "lines_by_month"
ONE = W / "lines.parquet"

# %% [markdown]
# ## 1 · Write Parquet, partitioned by month
#
# `COPY ... TO ... (FORMAT parquet, PARTITION_BY (month))` writes one folder per value,
# `month=2026-01/`, and the value lives in the folder name. Write the same rows once more as a
# single unpartitioned file, for comparison.

# %%
# ✏️ Exercise: write PART (partitioned by a month column 'YYYY-MM' of order_date) and ONE (one file)
def write_parquet(con):
    # BEGIN SOLUTION
    con.sql(f"""COPY (SELECT *, strftime(order_date, '%Y-%m') AS month FROM clean_order_lines)
                TO '{PART.as_posix()}' (FORMAT parquet, PARTITION_BY (month))""")
    con.sql(f"""COPY (SELECT *, strftime(order_date, '%Y-%m') AS month FROM clean_order_lines)
                TO '{ONE.as_posix()}' (FORMAT parquet)""")
    # END SOLUTION


# %%
done = True
try:
    write_parquet(con)
except NotImplementedError:
    done = False
    print("exercise not done yet: writing the reference files to continue")
    con.sql(f"COPY (SELECT *, strftime(order_date, '%Y-%m') AS month FROM clean_order_lines) TO '{PART.as_posix()}' (FORMAT parquet, PARTITION_BY (month))")
    con.sql(f"COPY (SELECT *, strftime(order_date, '%Y-%m') AS month FROM clean_order_lines) TO '{ONE.as_posix()}' (FORMAT parquet)")
folders = sorted(p.name for p in PART.iterdir())
if done:
    mde.check("lab14_partitions", folders)
print(folders)

# %% [markdown]
# ## 2 · Sizes
#
# The same rows, three ways. Parquet stores each column together, encoded and compressed.

# %%
def size(paths):
    return sum(p.stat().st_size for p in paths)

csv_bytes = size((mde.RAW / "orders").glob("*.csv"))
one_bytes = ONE.stat().st_size
part_bytes = size(PART.rglob("*.parquet"))
for name, b in [("CSV extracts", csv_bytes), ("Parquet, one file", one_bytes), ("Parquet, by month", part_bytes)]:
    print(f"{name:20} {b / 1e6:6.2f} MB")
print(f"CSV is {csv_bytes / one_bytes:.1f} times the single Parquet file")

# %% [markdown]
# ## 3 · Which files does a one-month query read?
#
# `EXPLAIN ANALYZE` runs the query and reports what the scan did. Find the lines that say how
# many files were scanned. Return them for the partitioned layout and for the single file.

# %%
Q = "SELECT sum(qty * unit_price) FROM {src} WHERE month = '2026-02'"


# %%
# ✏️ Exercise: the lines of the EXPLAIN ANALYZE text that contain 'Files' for a query over src
def scan_report(con, src: str) -> list[str]:
    # BEGIN SOLUTION
    text = con.sql("EXPLAIN ANALYZE " + Q.format(src=src)).fetchall()[0][1]
    return [line.strip(" │|") for line in text.splitlines() if "Files" in line]
    # END SOLUTION


# %%
part_src = f"read_parquet('{PART.as_posix()}/*/*.parquet', hive_partitioning = true)"
one_src = f"read_parquet('{ONE.as_posix()}')"
try:
    print("by month :", scan_report(con, part_src))
    print("one file :", scan_report(con, one_src))
except NotImplementedError:
    print("exercise not done yet")
feb_bytes = size((PART / "month=2026-02").glob("*.parquet"))
print(f"bytes in the February partition: {feb_bytes / 1e6:.2f} MB of {part_bytes / 1e6:.2f} MB")

# %% [markdown]
# ## 4 · Time it
#
# Three runs each; keep the fastest (the first run warms the file cache). The CSV source has to
# compute the month from the text date.

# %%
csv_src = f"(SELECT *, strftime(CAST(order_date AS DATE), '%Y-%m') AS month FROM read_csv('{mde.raw_glob()}', union_by_name = true, all_varchar = true) WHERE TRY_CAST(order_date AS DATE) IS NOT NULL) t"
csv_q = Q.format(src=csv_src).replace("qty * unit_price", "CAST(qty AS INTEGER) * CAST(unit_price AS DECIMAL(12, 2))")


def best_of(sql, n=3):
    times = []
    for _ in range(n):
        t = time.perf_counter()
        con.sql(sql).fetchall()
        times.append(time.perf_counter() - t)
    return min(times)


timings = {"CSV extracts": best_of(csv_q), "Parquet, one file": best_of(Q.format(src=one_src)),
           "Parquet, by month": best_of(Q.format(src=part_src))}
for k, v in timings.items():
    print(f"{k:20} {v * 1000:7.1f} ms")
same = {mde.one(con, csv_q)[0], mde.one(con, Q.format(src=one_src))[0], mde.one(con, Q.format(src=part_src))[0]}
assert len(same) == 1, "the three sources disagree"

# %% [markdown]
# ## 5 · Record it
#
# Timings are machine-dependent: the record says on what they were measured.

# %%
record = {"machine": f"{platform.system()} {platform.machine()}, {os.cpu_count()} logical CPUs",
          "rows": mde.one(con, "SELECT count(*) FROM clean_order_lines")[0],
          "csv_mb": round(csv_bytes / 1e6, 2), "parquet_mb": round(one_bytes / 1e6, 2),
          **{f"{k} ms": round(v * 1000, 1) for k, v in timings.items()}}
print(record)

# %% [markdown]
# ## Check yourself
#
# 1. At this size the times are a few milliseconds apart. What would change at a thousand times
#    the rows, and what would not?
# <details><summary>Answer</summary>The gap grows with the bytes parsed: CSV is parsed in full, Parquet reads only the
# columns and partitions asked for. The file and byte counts you measured do not depend on the
# machine; the milliseconds do.</details>
#
# 2. Why not partition by `order_id`?
# <details><summary>Answer</summary>Thousands of tiny files, each with its own overhead, and no query filters on one
# order. Partition on a low-cardinality column that queries filter on.</details>
#
# 3. The month is in the folder name, not in the file. What must a reader be told?
# <details><summary>Answer</summary>To read the folder names as a column (`hive_partitioning`); otherwise the column is
# missing.</details>
#
# **Carry forward:** the same partition column returns on Day 4 in the Delta table.

# %%
con.close()
