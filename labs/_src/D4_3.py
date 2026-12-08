# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["duckdb>=2.0", "numpy>=2", "pyarrow>=26", "deltalake>=1.7", "dbt-core>=1.12", "dbt-duckdb>=1.11", "dagster>=1.13", "pyyaml>=6"]
# ///
# %% [markdown]
# # Lab 4.3 · Orchestrate, fail, retry and read from a second engine
#
# Day 4 · Session 3 (Catalogues and multi-engine reads) · 45 min · graded lab · AI-tutor.
#
# The margin pipeline runs as three Dagster assets: the staged sources, the dbt star schema and
# the Delta table that finance reads. You break it in the middle of a run, recover by running it
# again, and prove two things: the table after recovery is the same table a clean run produces,
# and a second engine reads the snapshot from the table's own log, not from the warehouse.
#
# **Tasks**
# - [ ] 1 · Run the pipeline once and take the table's fingerprint (8 min)
# - [ ] 2 · Inject a failure while February is published and read the run history (6 min)
# - [ ] 3 · Re-run and prove the table is identical to the clean run (8 min)
# - [ ] 4 · Let a retry policy absorb the same failure inside one run (5 min)
# - [ ] 5 · Replay the Delta log and read a snapshot with DuckDB (14 min)
# - [ ] 6 · Write the run log you would hand to the assessor (4 min)
# - [ ] ✱ Stretch · Compact the table, then show that the second engine still reads the same figures at the new version and at the old one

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

import json
import logging
import mde, ref, pipeline

logging.getLogger("dagster").setLevel(logging.ERROR)
mde.ensure_data()
W = mde.work("lab43")          # this lab's folder: warehouse, Delta table, Dagster run storage
inst = pipeline.instance(W)    # run history is kept in W/dagster, so it survives the kernel
LAKE = W / "lake" / "fct_order_line"
print("work folder:", mde.rel(W))

# %% [markdown]
# ## 1 · A clean run and a fingerprint
#
# A fingerprint is a short value that changes whenever the table's content changes: here the row
# count, the total margin and an MD5 of every line's id and margin in a fixed order. Write it as
# one SQL query over a relation name, so you can point it at the warehouse or at a snapshot.

# %%
result = pipeline.run(W, inst)
print("run succeeded:", result.success)


# %%
# ✏️ Exercise: return (row count, total margin, md5 of "order_line_id|margin" joined in order_line_id order)
def fingerprint(con, relation: str):
    # BEGIN SOLUTION
    return mde.one(con, f"""
        SELECT count(*), sum(margin),
               md5(string_agg(order_line_id || '|' || CAST(margin AS VARCHAR), ',' ORDER BY order_line_id))
        FROM {relation}""")
    # END SOLUTION


# %%
# Check, with a safety net: the cells below still run when the exercise is not done yet
def _ref_fingerprint(con, relation):
    return mde.one(con, f"SELECT count(*), sum(margin), md5(string_agg(order_line_id || '|' || CAST(margin AS VARCHAR), ',' ORDER BY order_line_id)) FROM {relation}")

con = mde.connect(W / "warehouse.duckdb")
done_fp = True
try:
    clean = fingerprint(con, "prod.fct_order_line")
except NotImplementedError:
    done_fp = False
    fingerprint = _ref_fingerprint
    clean = fingerprint(con, "prod.fct_order_line")
con.close()
if done_fp:
    mde.check("lab43_clean_fingerprint", clean)
print("clean run: rows", clean[0], "| total margin", clean[1])

# %% [markdown]
# ## 2 · Break it in the middle
#
# The next run fails once while it publishes February, after January is already written. Run it
# and read the history: the run ends in FAILURE, and the table is now half new, half old.

# %%
pipeline.inject_failure(W, "2026-02")
failed = pipeline.run(W, inst)
print("run succeeded:", failed.success)
print("\n".join(pipeline.step_events(inst, failed.run_id)))
print("history:", [s for _, s in pipeline.run_history(inst)])

# %% [markdown]
# Look at the Delta log: which months did the failed run replace? A reader of the table between
# the failure and the repair sees a committed version, never a half-written file.

# %%
from deltalake import DeltaTable

for h in DeltaTable(str(LAKE)).history():
    print(h["version"], h["operation"], h.get("operationParameters", {}).get("predicate"))

# %% [markdown]
# ## 3 · Recover by running again
#
# Every step replaces what it writes, so the repair is simply the same run again. Prove it: the
# warehouse fingerprint after the re-run equals the clean one.

# %%
rerun = pipeline.run(W, inst)
print("run succeeded:", rerun.success)
con = mde.connect(W / "warehouse.duckdb")
after = fingerprint(con, "prod.fct_order_line")
con.close()
assert after == clean, "the re-run changed the table"
print("identical to the clean run:", after == clean)
print("history:", [s for _, s in pipeline.run_history(inst)])

# %% [markdown]
# ## 4 · The same failure, absorbed by a retry policy
#
# With `retries=1` the publishing step gets one more attempt inside the same run. The run ends in
# SUCCESS; its events show the failure and the restart.

# %%
pipeline.inject_failure(W, "2026-02")
retried = pipeline.run(W, inst, retries=1)
print("run succeeded:", retried.success)
print("\n".join(pipeline.step_events(inst, retried.run_id)))

# %% [markdown]
# ## 5 · A second engine reads the snapshot
#
# A Delta table is Parquet files plus a log. Each file in `_delta_log/` is one commit: lines
# with `add` (a file joins the table) and `remove` (a file leaves it). The files of version *v*
# are those added and not removed in commits 0 to *v*. Write that replay, then let DuckDB read
# exactly those files. The month is a partition: it lives in the folder name
# (`month=2026-02/`), not inside the file, so read with `hive_partitioning`.

# %%
# ✏️ Exercise: the data files (relative paths) of the table at version v, from the JSON commits only
def files_at_version(table: Path, v: int) -> list[str]:
    # BEGIN SOLUTION
    live = set()
    for n in range(v + 1):
        commit = Path(table) / "_delta_log" / f"{n:020d}.json"
        for line in commit.read_text(encoding="utf-8").splitlines():
            action = json.loads(line)
            if "add" in action:
                live.add(action["add"]["path"])
            elif "remove" in action:
                live.discard(action["remove"]["path"])
    return sorted(live)
    # END SOLUTION


# %%
# Check, with a safety net
def _ref_files(table, v):
    live = set()
    for n in range(v + 1):
        for line in (Path(table) / "_delta_log" / f"{n:020d}.json").read_text(encoding="utf-8").splitlines():
            a = json.loads(line)
            if "add" in a: live.add(a["add"]["path"])
            elif "remove" in a: live.discard(a["remove"]["path"])
    return sorted(live)

latest = DeltaTable(str(LAKE)).version()
done_replay = True
try:
    files = files_at_version(LAKE, latest)
except NotImplementedError:
    done_replay = False
    files_at_version = _ref_files
    files = files_at_version(LAKE, latest)
expected = sorted(Path(u).resolve().relative_to(LAKE.resolve()).as_posix() for u in DeltaTable(str(LAKE)).file_uris())
assert files == expected, "the replay disagrees with the table's own file list"
print(f"version {latest}: {len(files)} files")


# %%
def snapshot_view(con, v: int, name: str = "snap"):
    paths = [(LAKE / f).as_posix() for f in files_at_version(LAKE, v)]
    con.sql(f"CREATE OR REPLACE VIEW {name} AS SELECT * FROM read_parquet({paths}, hive_partitioning = true)")

duck = mde.connect()
snapshot_view(duck, latest)
second = fingerprint(duck, "snap")
print("second engine equals the warehouse:", second == clean)
if done_fp and done_replay:
    mde.check("lab43_snapshot_fingerprint", second)

# %% [markdown]
# Time travel is the same replay at an earlier version. Read the version written by the failed
# run: January new, February and March still from the run before. Same figures as the clean run,
# because the data did not change between runs; the log still shows which commit wrote what.

# %%
failed_version = [h["version"] for h in DeltaTable(str(LAKE)).history() if h["operation"] == "WRITE"]
v_mid = sorted(failed_version)[3]  # clean run wrote 0..2; the failed run wrote 3 (January only)
snapshot_view(duck, v_mid, "mid")
print("version", v_mid, "months:", duck.sql("SELECT month, count(*) FROM mid GROUP BY month ORDER BY month").fetchall())

# %% [markdown]
# ## 6 · The run log for the assessor
#
# The assessor wants the history, the evidence of identity and the snapshot read, with no path
# of your computer in it.

# %%
log = {
    "runs": [s for _, s in pipeline.run_history(inst)],
    "clean_fingerprint": [clean[0], str(clean[1]), clean[2]],
    "after_rerun_equal": after == clean,
    "second_engine_equal": second == clean,
    "delta_version_read": latest,
    "table": mde.rel(LAKE),
}
(W / "run_log.json").write_text(json.dumps(log, indent=1), encoding="utf-8")
print(json.dumps(log, indent=1))
mde.check("lab43_runs", log["runs"])

# %% [markdown]
# ## Check yourself
#
# 1. Why is "run it again" a safe repair for this pipeline, and what single change to
#    `publish_month` would make it unsafe?
# <details><summary>Answer</summary>Each month is written with overwrite and a predicate, so a second write replaces the month
# instead of adding to it. Switching to append would double February on the re-run.</details>
#
# 2. The failed run left January new and February old. Could finance have read a half-written
#    February file?
# <details><summary>Answer</summary>No. A reader sees the files of a committed version only; the failed attempt never
# committed February, so readers saw the previous February.</details>
#
# 3. Your DuckDB view read Parquet files directly. What did it need from the table format, and
#    what would a production reader add?
# <details><summary>Answer</summary>The list of live files for a version, from the log. A production reader (DuckDB's
# delta extension, Spark, Trino) also reads checkpoints, deletion vectors and column mapping.</details>
#
# **Carry forward:** `work/lab43/run_log.json` is the shape of the evidence the capstone asks for.

# %%
duck.close()
