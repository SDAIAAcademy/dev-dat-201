# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["duckdb>=2.0", "numpy>=2", "pyarrow>=26", "deltalake>=1.7", "dbt-core>=1.12", "dbt-duckdb>=1.11", "pyyaml>=6"]
# ///
# %% [markdown]
# # Lab 4.4 · Erase one customer everywhere
#
# Day 4 · Session 4 (Erasure through history and snapshots) · 30 min · an addition to the
# entry's lab lines · AI-tutor: an assistant may explain, it does not write your code.
#
# A sole-trader customer, `CU-00137`, asks the trading company to destroy their personal data.
# The data protection officer has approved the request; you carry it out in the pipeline. Type 2
# history and table snapshots were built to keep the past, so the customer survives in more places
# than the current tables. You find every one, delete, make sure no old snapshot can bring them
# back, and write a record of the erasure that itself holds no personal data.
#
# The PDPL defines destruction as an action that makes personal data unreadable and irretrievable,
# or makes it impossible to identify its subject (Article 1), and gives the data subject the right
# to request it in the cases Article 4 sets out. How the company carries a request out in its pipeline is its own
# procedure, which is what this lab writes.
#
# **Tasks**
# - [ ] 1 · List every table and snapshot that holds the customer (6 min)
# - [ ] 2 · Delete from history rows and served tables (6 min)
# - [ ] 3 · Unlink them in the Delta table; time travel still finds them (5 min)
# - [ ] 4 · Vacuum and prove no version returns them (8 min)
# - [ ] 5 · Write the erasure record (5 min)
# - [ ] ✱ Stretch · Say what happens to the raw extracts, and draft the rule the data protection officer should approve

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

import json, re
from datetime import date
from deltalake import DeltaTable
import mde, pipeline, ref

W = mde.work("lab44")
DB = W / "warehouse.duckdb"
LAKE = W / "lake" / "fct_order_line"
ref.build_sources(DB)
PROJ = mde.dbt_project(W)
assert mde.dbt(PROJ, "build", "--target", "prod", db=DB).success
con = mde.connect(DB)
for m in pipeline.MONTHS:  # versions 0, 1, 2: one per month
    pipeline.publish_month(con, LAKE, m)
pipeline.publish_month(con, LAKE, "2026-03")  # version 3: March republished after a fix
KEY = mde.pseudonym("CU-00137")  # the pipeline never stores the code itself, only this key
print("Delta versions:", DeltaTable(str(LAKE)).version() + 1, "| the request's key:", KEY[:7] + "...")

# %% [markdown]
# ## 1 · Where is the customer?
#
# The warehouse holds the customer by `customer_key` in some tables and by `customer_sk` (a key of
# one customer version) in others. List every table in every schema of the warehouse, and every
# version of the Delta table, with how many rows refer to the customer. Return only places with
# at least one row.

# %%
def customer_sks(c) -> list[str]:
    return [r[0] for r in c.sql("SELECT DISTINCT customer_sk FROM prod.dim_customer WHERE customer_key = ? ORDER BY 1", params=[KEY]).fetchall()]


SKS = customer_sks(con)


# %%
# ✏️ Exercise: where_is() -> sorted [(place, rows)] with place "schema.table" or "delta@v<version>"
def where_is() -> list[tuple[str, int]]:
    # BEGIN SOLUTION
    out = []
    cols = con.sql("""SELECT table_schema, table_name, column_name FROM information_schema.columns
                      WHERE column_name IN ('customer_key', 'customer_sk') ORDER BY ALL""").fetchall()
    for schema, table, column in cols:
        vals = [KEY] if column == "customer_key" else SKS
        n = mde.one(con, f"SELECT count(*) FROM {schema}.{table} WHERE {column} IN ({', '.join('?' * len(vals))})", vals)[0]
        if n:
            out.append((f"{schema}.{table}", n))
    for v in range(DeltaTable(str(LAKE)).version() + 1):
        try:
            t = DeltaTable(str(LAKE), version=v).to_pyarrow_table()
        except Exception:
            continue
        con.register("snap", t)
        n = mde.one(con, f"SELECT count(*) FROM snap WHERE customer_sk IN ({', '.join('?' * len(SKS))})", SKS)[0]
        con.unregister("snap")
        if n:
            out.append((f"delta@v{v}", n))
    return sorted(set(out))
    # END SOLUTION


# %%
try:
    before = where_is()
    for place, n in before:
        print(f"{place:32} {n}")
    mde.check("lab44_where", before)
except NotImplementedError:
    print("exercise not done yet")

# %% [markdown]
# ## 2 · The warehouse
#
# Delete the customer from the source tables (`src`), then rebuild the dbt project in production
# so that every staging view, dimension, fact and mart is rebuilt without them. Their order lines
# stay, for the company's revenue: only the link to the person goes. Set `customer_key` of their
# lines in `src.order_lines_versions` to the constant `'PK-erased'`, and delete their rows from
# `src.customer_history`.

# %%
# ✏️ Exercise: erase_warehouse() deletes and unlinks in src, then rebuilds prod with dbt
def erase_warehouse():
    # BEGIN SOLUTION
    con.sql("DELETE FROM src.customer_history WHERE customer_key = ?", params=[KEY])
    con.sql("UPDATE src.order_lines_versions SET customer_key = 'PK-erased' WHERE customer_key = ?", params=[KEY])
    con.close()
    res = mde.dbt(PROJ, "build", "--target", "prod", "--exclude", "not_null_fct_order_line_customer_sk", db=DB)
    return res
    # END SOLUTION


# %%
try:
    res = erase_warehouse()
    print("rebuild:", "succeeded" if res.success else "had failures", "|", [(n, s) for n, s in mde.dbt_results(res) if s not in ("success", "pass")])
except NotImplementedError:
    print("exercise not done yet")
    con.close()
con = mde.connect(DB)

# %% [markdown]
# The `not_null` test on `fct_order_line.customer_sk` would now fail for the unlinked lines: an
# erased customer has no dimension row. Decide what the test should say instead: lines with
# `customer_key = 'PK-erased'` are allowed a NULL. (The solution leaves that one test out of this
# rebuild with `--exclude`; the capstone writes the rule into the model's tests.)
#
# ## 3 · The Delta table remembers
#
# The Delta table is the published order-line fact, so the same rule applies as in the warehouse:
# the lines stay, the link to the person goes. Set `customer_sk` to NULL on the customer's lines
# (`DeltaTable.update` with a predicate on `customer_sk`); do not delete the lines, or the
# published revenue no longer matches the warehouse. Then look at version 0 again.

# %%
# ✏️ Exercise: unlink_in_delta() -> rows updated
def unlink_in_delta() -> int:
    # BEGIN SOLUTION
    pred = "customer_sk IN (" + ", ".join(f"'{s}'" for s in SKS) + ")"
    return DeltaTable(str(LAKE)).update(updates={"customer_sk": "NULL"}, predicate=pred)["num_updated_rows"]
    # END SOLUTION


# %%
DELETE_V = None
try:
    print("unlinked in the latest version:", unlink_in_delta())
    DELETE_V = DeltaTable(str(LAKE)).version()
    after_delete = where_is()
    print(after_delete)
    mde.check("lab44_after_delete", after_delete)
except NotImplementedError:
    print("exercise not done yet")

# %% [markdown]
# ## 4 · Vacuum, then prove it
#
# Old versions still point at files that hold the customer. `vacuum` deletes every file no longer
# in the latest version once it is older than the retention period; with zero retention (the
# safety check switched off on purpose, with the data protection officer's approval) that is all
# of them. Afterwards, no version that can still be read may return the customer, and the files
# must be gone from disk.

# %%
# ✏️ Exercise: vacuum() -> number of files deleted
def vacuum() -> int:
    # BEGIN SOLUTION
    return len(DeltaTable(str(LAKE)).vacuum(retention_hours=0, enforce_retention_duration=False, dry_run=False))
    # END SOLUTION


# %%
try:
    print("files deleted:", vacuum())
    after = where_is()
    print("places still holding the customer:", after or "none")
    readable = []
    for v in range(DeltaTable(str(LAKE)).version() + 1):
        try:
            DeltaTable(str(LAKE), version=v).to_pyarrow_table()
            readable.append(v)
        except Exception:
            pass
    print("versions still readable:", readable)
    mde.check("lab44_after_vacuum", [after, readable])
except NotImplementedError:
    print("exercise not done yet")

# %%
log_hits = sum(sum(s in p.read_text(encoding="utf-8") for s in SKS) for p in (LAKE / "_delta_log").glob("*.json"))
print("log files that still mention one of the customer's version keys (in file statistics):", log_hits)

# %% [markdown]
# Read that last number. The log keeps each file's statistics (minimum and maximum per column),
# and a version key at the edge of a file's range is written there. The key is a pseudonym, but
# it is still about the person: the procedure has to cover the log too, by checkpointing and
# expiring old log entries, or by a rule that the version key is left out of file statistics.
#
# ## 5 · The erasure record
#
# The record proves the request was carried out. It holds no personal data: no customer code,
# no pseudonym, no version key. Write it to `work/lab44/erasure_record.json`.

# %%
# ✏️ Exercise: record() -> a dict: request reference, date, approval role, places processed with rows, Delta version and files vacuumed, residual risks
def record() -> dict:
    # BEGIN SOLUTION
    return {"request": "ER-2026-001", "completed_on": date(2026, 4, 15).isoformat(),
            "approved_by": "data protection officer", "carried_out_by": "data engineer",
            "warehouse": [{"place": p, "rows_before": n} for p, n in before if not p.startswith("delta")],
            "delta_table": {"table": mde.rel(LAKE), "versions_holding_before": [p for p, _ in before if p.startswith("delta")],
                            "delete_version": DELETE_V, "vacuum_retention_hours": 0,
                            "versions_readable_after": readable},
            "residual": ["raw extracts and customer file (see the stretch)", f"file statistics in {log_hits} log files"]}
    # END SOLUTION


# %%
try:
    rec = record()
    text = json.dumps(rec, indent=1)
    assert not re.search(r"CU-\d|PK-[0-9a-f]{6}|" + "|".join(SKS), text), "the record holds personal data"
    assert not re.search(r"[A-Za-z]:[\\/]|/home/|/Users/", text), "the record holds a path of this computer"
    (W / "erasure_record.json").write_text(text, encoding="utf-8")
    print(text)
except NotImplementedError:
    print("exercise not done yet")

# %% [markdown]
# ## Check yourself
#
# 1. Why unlink the customer's order lines instead of deleting them?
# <details><summary>Answer</summary>The company keeps its own sales and revenue; the request is about the person. The
# lines lose the link to the customer and nothing else.</details>
#
# 2. After the unlink, the latest version had no rows that point to the customer. Why was that not enough?
# <details><summary>Answer</summary>Time travel reads older versions whose files still hold the rows. Only removing those
# files (vacuum) makes the data irretrievable from the table.</details>
#
# 3. The record holds no pseudonym. How would an auditor check it?
# <details><summary>Answer</summary>Against the request reference, kept with the approval in the privacy team's own
# system, and by re-running the search of step 1 with the key held there.</details>
#
# **Carry forward:** the capstone asks for the erasure procedure in the README and a test that
# the served layer holds no erased key.

# %% [markdown]
# ## ✱ Stretch · The raw zone
#
# Rebuild the sources from the raw files as the pipeline does every night. Is the customer back?
# Then draft the rule the data protection officer should approve.

# %%
# ✏️ Stretch: comes_back() -> rows of the customer in src.customer_history after a rebuild from raw
def comes_back() -> int:
    # BEGIN SOLUTION
    con.close()
    ref.build_sources(DB)
    c = mde.connect(DB)
    n = mde.one(c, "SELECT count(*) FROM src.customer_history WHERE customer_key = ?", [KEY])[0]
    c.close()
    return n
    # END SOLUTION


# %%
try:
    print("rows back after a rebuild from raw:", comes_back())
except NotImplementedError:
    print("stretch not done")
    con.close()

# %% [markdown]
# ✏️ *Draft the rule: erase from the raw files too (rewrite them without the customer), or keep a
# suppression list of erased keys that every rebuild applies, with who holds it and for how long.*
