# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["duckdb>=2.0", "numpy>=2", "pyarrow>=26", "deltalake>=1.7"]
# ///
# %% [markdown]
# # Lab 4.2 · The mart as a Delta table
#
# Day 4 · Session 2 (Snapshots, schema evolution, time travel and compaction) · 30 min · an
# addition to the entry's lab lines · AI-tutor: an assistant may explain, it does not write your code.
#
# A folder of Parquet files becomes a table when a transaction log says which files make up each
# version. You write the order lines to Delta Lake week by week, add March with a column the
# earlier weeks never had, read an earlier version, compact the small files, and read the history
# the log keeps.
#
# **Tasks**
# - [ ] 1 · Write January and February (5 min)
# - [ ] 2 · Add March with the new channel column (7 min)
# - [ ] 3 · Read version 0 and the latest version (6 min)
# - [ ] 4 · Compact and compare file counts (7 min)
# - [ ] 5 · Read the history and explain each commit (5 min)
# - [ ] ✱ Stretch · Vacuum a copy with zero retention and show what time travel loses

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

import shutil
from deltalake import DeltaTable, write_deltalake
import mde, ref

W = mde.work("lab42")
TABLE = W / "lake" / "order_lines"
con = mde.connect()
ref.latest_order_lines(con)
con.sql("""CREATE OR REPLACE TABLE lines AS
           SELECT order_id, line_no, order_date, strftime(order_date, '%Y-%m') AS month, branch_code,
                  item_code, qty, unit_price, discount_pct, status, channel,
                  CAST(date_trunc('week', order_date) AS DATE) AS week
           FROM order_lines ORDER BY order_id, line_no""")
WEEKS = [r[0] for r in con.sql("SELECT DISTINCT week FROM lines WHERE month < '2026-03' ORDER BY week").fetchall()]
print(len(WEEKS), "weeks before March; table at", mde.rel(TABLE))


def files(table) -> int:
    return len(DeltaTable(str(table)).file_uris())


# %% [markdown]
# ## 1 · January and February, a week at a time
#
# Append each week's lines (without the `channel` column, which the source did not send yet,
# and without the helper column `week`) to the Delta table, partitioned by `month`. One append
# is one commit, so one version.

# %%
# ✏️ Exercise: write_weeks() appends one commit per week in WEEKS
def write_weeks():
    # BEGIN SOLUTION
    for w in WEEKS:
        data = con.sql(f"SELECT * EXCLUDE (channel, week) FROM lines WHERE week = DATE '{w}' AND month < '2026-03'").to_arrow_table()
        write_deltalake(str(TABLE), data, mode="append", partition_by=["month"])
    # END SOLUTION


# %%
done_weeks = True
try:
    write_weeks()
except NotImplementedError:
    done_weeks = False
    print("exercise not done yet: writing the reference weeks to continue")
    for w in WEEKS:
        write_deltalake(str(TABLE), con.sql(f"SELECT * EXCLUDE (channel, week) FROM lines WHERE week = DATE '{w}' AND month < '2026-03'").to_arrow_table(), mode="append", partition_by=["month"])
dt = DeltaTable(str(TABLE))
print("version", dt.version(), "| files", files(TABLE), "| columns", dt.schema().to_arrow().names)
if done_weeks:
    mde.check("lab42_weeks", [dt.version(), files(TABLE)])

# %% [markdown]
# ## 2 · March brings a column
#
# Append all of March **with** `channel`. A plain append refuses a schema that differs from the
# table's; try it, read the error, then allow the table's schema to grow (`schema_mode="merge"`).

# %%
march = con.sql("SELECT * EXCLUDE (week) FROM lines WHERE month = '2026-03'").to_arrow_table()
try:
    write_deltalake(str(TABLE), march, mode="append", partition_by=["month"])
except Exception as e:
    print(type(e).__name__, "-", str(e).splitlines()[0][:160])


# %%
# ✏️ Exercise: append March so that the table gains the channel column
def add_march():
    # BEGIN SOLUTION
    write_deltalake(str(TABLE), march, mode="append", partition_by=["month"], schema_mode="merge")
    # END SOLUTION


# %%
try:
    add_march()
except NotImplementedError:
    print("exercise not done yet: appending with the reference call to continue")
    write_deltalake(str(TABLE), march, mode="append", partition_by=["month"], schema_mode="merge")
dt = DeltaTable(str(TABLE))
print("version", dt.version(), "| columns", dt.schema().to_arrow().names)

# %% [markdown]
# ## 3 · Time travel
#
# Load version 0 and the latest version. Count rows and say which columns each has. Old files
# were never rewritten: what does the latest version show for `channel` in January?

# %%
# ✏️ Exercise: snapshot(version) -> (rows, column names) of that version
def snapshot(version: int | None) -> tuple[int, list[str]]:
    # BEGIN SOLUTION
    t = (DeltaTable(str(TABLE), version=version) if version is not None else DeltaTable(str(TABLE))).to_pyarrow_table()
    return t.num_rows, sorted(t.column_names)
    # END SOLUTION


# %%
try:
    v0, latest = snapshot(0), snapshot(None)
    print("version 0:", v0[0], "rows | latest:", latest[0], "rows | added columns:", sorted(set(latest[1]) - set(v0[1])))
    mde.check("lab42_versions", [v0, latest])
    t = DeltaTable(str(TABLE)).to_pyarrow_table()
    jan = con.sql("SELECT count(*) AS rows, count(channel) AS with_channel FROM t WHERE month = '2026-01'").fetchall()
    print("January in the latest version (rows, rows with a channel):", jan)
except NotImplementedError:
    print("exercise not done yet")

# %% [markdown]
# ## 4 · Compaction
#
# Each weekly append left small files. Compact the table (`optimize.compact()`), then compare the
# number of files in the latest version before and after, and check that the rows did not change.

# %%
# ✏️ Exercise: compact() -> (files before, files after, rows before, rows after)
def compact() -> tuple[int, int, int, int]:
    # BEGIN SOLUTION
    before_files, before_rows = files(TABLE), DeltaTable(str(TABLE)).to_pyarrow_table().num_rows
    DeltaTable(str(TABLE)).optimize.compact()
    return before_files, files(TABLE), before_rows, DeltaTable(str(TABLE)).to_pyarrow_table().num_rows
    # END SOLUTION


# %%
try:
    c = compact()
    print("files %d -> %d | rows %d -> %d" % c)
    mde.check("lab42_compact", c)
    on_disk = len(list(TABLE.rglob("*.parquet")))
    print("Parquet files still on disk:", on_disk, "(the old ones stay until a vacuum)")
except NotImplementedError:
    print("exercise not done yet")

# %% [markdown]
# ## 5 · The history
#
# The log records every commit: its version, operation and parameters.

# %%
hist = sorted(DeltaTable(str(TABLE)).history(), key=lambda h: h["version"])
for h in hist:
    params = h.get("operationParameters", {})
    print(h["version"], h["operation"], {k: params[k] for k in ("mode", "partitionBy") if k in params})
ops = [h["operation"] for h in hist]
mde.check("lab42_history", ops)
print(sorted(p.name for p in (TABLE / "_delta_log").glob("*.json"))[:3], "...")

# %% [markdown]
# ✏️ *For each kind of commit in the history, one line: what did it add to the log, and which
# files did it make live or retire?*
#
# ## Check yourself
#
# 1. Version 0 still reads after March was added and the table compacted. Why?
# <details><summary>Answer</summary>A version is a list of live files written in the log. Appends and compaction add
# files and mark others removed in new log entries; the old files stay on disk until a vacuum.</details>
#
# 2. Why did the append of March fail until you allowed schema evolution?
# <details><summary>Answer</summary>The table's schema is part of its log. A write with a different schema is refused
# unless the writer says the schema may grow; then earlier files read the new column as null.</details>
#
# 3. What does compaction change for a reader, and what not?
# <details><summary>Answer</summary>Fewer, larger files to open; the rows and the figures are the same. The history gains
# one commit.</details>
#
# **Carry forward:** Lab 4.3 publishes the margin fact to a Delta table and reads it from a
# second engine through this log.

# %% [markdown]
# ## ✱ Stretch · Vacuum
#
# Copy the table, vacuum the copy with zero retention (the safety check must be switched off on
# purpose), and try to read version 0 of the copy.

# %%
# ✏️ Stretch: vacuum_copy() -> (files deleted, what reading version 0 of the copy gives)
def vacuum_copy():
    # BEGIN SOLUTION
    copy = W / "lake" / "order_lines_copy"
    shutil.copytree(TABLE, copy)
    deleted = DeltaTable(str(copy)).vacuum(retention_hours=0, enforce_retention_duration=False, dry_run=False)
    try:
        n = DeltaTable(str(copy), version=0).to_pyarrow_table().num_rows
        return len(deleted), f"version 0 read: {n} rows"
    except Exception as e:
        return len(deleted), f"version 0 fails: {type(e).__name__}"
    # END SOLUTION


# %%
try:
    print(vacuum_copy())
except NotImplementedError:
    print("stretch not done")

# %%
con.close()
