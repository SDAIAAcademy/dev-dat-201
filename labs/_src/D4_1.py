# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["duckdb>=2.0", "numpy>=2", "dbt-core>=1.12", "dbt-duckdb>=1.11", "dagster>=1.13", "pyyaml>=6"]
# ///
# %% [markdown]
# # Lab 4.1 · Monthly partitions and a one-month backfill
#
# Day 4 · Session 1 (Retries, backfills and data-aware scheduling) · 30 min · an addition to the
# entry's lab lines · AI-tutor: an assistant may explain, it does not write your code.
#
# The finance lead's monthly figures become a Dagster asset with one partition per month. Each
# materialisation records a fingerprint of the month's input. A late correction arrives for
# January; instead of rebuilding the quarter, you find the months whose input changed and
# backfill only those.
#
# **Tasks**
# - [ ] 1 · Define the monthly partitioned asset (7 min)
# - [ ] 2 · Materialise three months and read their metadata (6 min)
# - [ ] 3 · Apply the late correction (4 min)
# - [ ] 4 · Find the months whose input fingerprint changed (7 min)
# - [ ] 5 · Backfill those months only (6 min)
# - [ ] ✱ Stretch · Add a retry policy with a delay and show its events in the run's log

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

import dagster as dg
import mde, pipeline, ref

W = mde.work("lab41")
DB = W / "warehouse.duckdb"
ref.build_sources(DB)
PROJ = mde.dbt_project(W)
assert mde.dbt(PROJ, "build", "--target", "prod", db=DB).success
INST = pipeline.instance(W)  # run history and materialisations, kept in the work folder
QUIET = {"loggers": {"console": {"config": {"log_level": "ERROR"}}}}
MONTHS = dg.StaticPartitionsDefinition(pipeline.MONTHS)
c = mde.connect(DB)
c.sql("CREATE SCHEMA IF NOT EXISTS served; CREATE TABLE IF NOT EXISTS served.margin_by_month (month VARCHAR, lines BIGINT, net_revenue DECIMAL(38, 2), margin DECIMAL(38, 2))")
c.close()


def fingerprint(con, month: str) -> str:
    """A hash of everything the month's figure is computed from: its completed lines and their margins."""
    return mde.one(con, """SELECT md5(string_agg(order_line_id || '|' || net_revenue || '|' || margin, ',' ORDER BY order_line_id))
                           FROM prod.fct_order_line WHERE month = ? AND status = 'completed'""", [month])[0]


# %% [markdown]
# ## 1 · The asset
#
# Write the body of one month's materialisation: replace that month's row in
# `served.margin_by_month` (delete, then insert, so a re-run never doubles it) from
# `prod.fct_order_line`, completed lines only, and return the metadata to record: `lines`,
# `margin` (as text, so no rounding creeps in) and `input_fingerprint`.

# %%
# ✏️ Exercise: compute_month(con, month) -> metadata dict
def compute_month(con, month: str) -> dict:
    # BEGIN SOLUTION
    con.sql("DELETE FROM served.margin_by_month WHERE month = ?", params=[month])
    con.sql("""INSERT INTO served.margin_by_month
               SELECT month, count(*), sum(net_revenue), sum(margin) FROM prod.fct_order_line
               WHERE month = ? AND status = 'completed' GROUP BY month""", params=[month])
    lines, margin = mde.one(con, "SELECT lines, margin FROM served.margin_by_month WHERE month = ?", [month])
    return {"lines": lines, "margin": str(margin), "input_fingerprint": fingerprint(con, month)}
    # END SOLUTION


# %%
def make_asset(retry_policy=None):
    @dg.asset(partitions_def=MONTHS, retry_policy=retry_policy,
              description="Completed lines, net revenue and margin of one month, for the finance lead")
    def monthly_margin(context) -> None:
        con = mde.connect(DB)
        try:
            meta = compute_month(con, context.partition_key)
        finally:
            con.close()
        context.add_output_metadata(meta)
    return monthly_margin


ASSET = make_asset()


def materialise(month: str, asset=None):
    return dg.materialize([asset or ASSET], partition_key=month, instance=INST, run_config=QUIET, raise_on_error=False)


# %% [markdown]
# ## 2 · Three months
#
# Materialise each month, then read back from the instance the latest materialisation of each
# partition and its metadata.

# %%
def recorded(month: str) -> dict:
    res = INST.fetch_materializations(dg.AssetRecordsFilter(asset_key=dg.AssetKey("monthly_margin"), asset_partitions=[month]), limit=1)
    meta = res.records[0].asset_materialization.metadata if res.records else {}
    return {k: v.value for k, v in meta.items()}


done = True
c = mde.connect(DB)
try:
    compute_month(c, pipeline.MONTHS[0])
except NotImplementedError:
    done = False
    print("exercise not done yet")
finally:
    c.close()
if done:
    for m in pipeline.MONTHS:
        print(m, "success" if materialise(m).success else "FAILED")
    first = {m: recorded(m) for m in pipeline.MONTHS}
    for m, meta in first.items():
        print(m, meta["lines"], "lines | margin", meta["margin"], "| fingerprint", meta["input_fingerprint"][:10])
    mde.check("lab41_first", [[m, first[m]["lines"], first[m]["margin"]] for m in pipeline.MONTHS])

# %% [markdown]
# ## 3 · A late correction
#
# Two weeks after the quarter closed, the sales system re-sends one January line: it was
# returned. The correction reaches the sources as a new version, and the nightly dbt build
# rebuilds the fact. Nothing in Dagster has run yet.

# %%
c = mde.connect(DB)
line = c.sql("""SELECT * FROM src.order_lines_versions WHERE order_date = DATE '2026-01-20' AND status = 'completed'
                ORDER BY order_id, line_no LIMIT 1""").fetchall()[0]
c.sql("""INSERT INTO src.order_lines_versions
         SELECT * REPLACE ('returned' AS status, TIMESTAMP '2026-04-14 09:30:00' AS updated_at,
                           TIMESTAMP '2026-04-16 02:00:00' AS extracted_at, 'EX-16' AS extract_id)
         FROM src.order_lines_versions WHERE order_id = ? AND line_no = ? QUALIFY row_number() OVER (ORDER BY updated_at DESC) = 1""",
      params=[line[3], line[4]])
c.close()
assert mde.dbt(PROJ, "build", "--target", "prod", db=DB).success
print("correction applied to", line[3], "line", line[4])


# %% [markdown]
# ## 4 · Which months changed?
#
# Compare each month's input fingerprint now with the one recorded at its last materialisation.

# %%
# ✏️ Exercise: changed_months() -> sorted months whose current fingerprint differs from the recorded one
def changed_months() -> list[str]:
    # BEGIN SOLUTION
    con = mde.connect(DB)
    try:
        return sorted(m for m in pipeline.MONTHS if fingerprint(con, m) != recorded(m).get("input_fingerprint"))
    finally:
        con.close()
    # END SOLUTION


# %%
try:
    stale = changed_months()
    print("months to backfill:", stale)
    mde.check("lab41_stale", stale)
except NotImplementedError:
    print("exercise not done yet")
    stale = []

# %% [markdown]
# ## 5 · Backfill only those
#
# Materialise the stale months, then show that the other months were not touched (their
# materialisation count is still one) and that the served table is right.

# %%
if done:
    for m in stale:
        print("backfill", m, "success" if materialise(m).success else "FAILED")
    counts = {m: len(INST.fetch_materializations(dg.AssetRecordsFilter(asset_key=dg.AssetKey("monthly_margin"), asset_partitions=[m]), limit=10).records) for m in pipeline.MONTHS}
    print("materialisations per month:", counts)
    c = mde.connect(DB)
    served = c.sql("SELECT month, lines, margin FROM served.margin_by_month ORDER BY month").fetchall()
    c.close()
    print(served)
    mde.check("lab41_backfill", [counts, served])
    print("still stale:", changed_months())

# %% [markdown]
# ## Check yourself
#
# 1. Why record a fingerprint of the input rather than the time of the last run?
# <details><summary>Answer</summary>A time says when something ran, not whether its input changed. The fingerprint
# changes exactly when the rows the month is computed from change.</details>
#
# 2. The correction was for January but arrived in April. Which partition does it belong to?
# <details><summary>Answer</summary>January: partitions follow the business date (the order date), so the late line
# lands in the month finance reports it in.</details>
#
# 3. What would trigger this backfill without a person, in production?
# <details><summary>Answer</summary>A sensor or an automation condition on the asset: run when an upstream asset's
# data for that partition changed, not on a clock alone.</details>
#
# **Carry forward:** Lab 4.3 runs the whole pipeline as assets and breaks it on purpose.

# %% [markdown]
# ## ✱ Stretch · Retries with a delay
#
# Make the January computation fail once (a flaky connection), give the asset a retry policy
# with a one-second delay, and print the step events of the run.

# %%
# ✏️ Stretch: run January with a retry policy through one injected failure; return its step events
def retry_once():
    # BEGIN SOLUTION
    flag = W / "flaky_once"
    flag.write_text("1", encoding="utf-8")
    inner = compute_month

    def flaky(con, month):
        if flag.exists():
            flag.unlink()
            raise ConnectionError("connection reset while reading the fact")
        return inner(con, month)

    globals()["compute_month"] = flaky
    try:
        res = materialise("2026-01", make_asset(dg.RetryPolicy(max_retries=2, delay=1)))
    finally:
        globals()["compute_month"] = inner
    return res.success, pipeline.step_events(INST, res.run_id)
    # END SOLUTION


# %%
try:
    print(retry_once() if done else "the asset is not written yet")
except NotImplementedError:
    print("stretch not done")
