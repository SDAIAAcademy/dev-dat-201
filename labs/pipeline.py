"""The margin pipeline as orchestrated assets (Dagster), and the Delta Lake publishing step.

    import pipeline
    defs = pipeline.assets(workdir)             # sources -> mart_models -> published_mart
    inst = pipeline.instance(workdir)           # run history kept in workdir/dagster
    pipeline.inject_failure(workdir, "2026-02") # the next publish fails once, after January is written

Every step can run again safely: the sources are rebuilt from the raw files, dbt rebuilds the
tables, and each month of the Delta table is replaced as a whole (overwrite with a predicate).
"""
from __future__ import annotations

import json
from pathlib import Path

import mde
import ref

MONTHS = ["2026-01", "2026-02", "2026-03"]


def instance(workdir: Path):
    import dagster as dg

    home = Path(workdir) / "dagster"
    home.mkdir(parents=True, exist_ok=True)
    return dg.DagsterInstance.local_temp(tempdir=str(home))


def inject_failure(workdir: Path, month: str):
    (Path(workdir) / "fail_once.json").write_text(json.dumps({"month": month}), encoding="utf-8")


def _maybe_fail(workdir: Path, month: str):
    flag = Path(workdir) / "fail_once.json"
    if flag.exists() and json.loads(flag.read_text(encoding="utf-8"))["month"] == month:
        flag.unlink()  # fails once: the injected fault is gone on the next attempt
        raise RuntimeError(f"injected failure while publishing {month}: storage connection dropped")


def publish_month(con, table_path: Path, month: str):
    """Replace one month of the Delta table with the warehouse's rows for that month."""
    from deltalake import write_deltalake

    data = con.sql(f"SELECT * FROM prod.fct_order_line WHERE month = '{month}' ORDER BY order_line_id").to_arrow_table()
    write_deltalake(str(table_path), data, mode="overwrite", predicate=f"month = '{month}'", partition_by=["month"])
    return data.num_rows


def assets(workdir: Path, retries: int = 0):
    import dagster as dg

    workdir = Path(workdir)
    db = workdir / "warehouse.duckdb"
    lake = workdir / "lake" / "fct_order_line"
    policy = dg.RetryPolicy(max_retries=retries, delay=0) if retries else None

    @dg.asset(description="Staged sources rebuilt from the raw extracts, the API and the change feed")
    def sources(context) -> None:
        ref.build_sources(db)
        con = mde.connect(db)
        n = mde.one(con, "SELECT count(*) FROM src.order_lines_versions")[0]
        con.close()
        context.add_output_metadata({"order_line_versions": n})

    @dg.asset(deps=[sources], description="dbt build of the star schema, tests included, prod target")
    def mart_models(context) -> None:
        proj = mde.dbt_project(workdir)
        res = mde.dbt(proj, "build", "--target", "prod", db=db)
        failed = [r for r in mde.dbt_results(res) if r[1] not in ("success", "pass")]
        if not res.success:
            raise RuntimeError(f"dbt build failed: {failed}")
        context.add_output_metadata({"nodes": len(mde.dbt_results(res))})

    @dg.asset(deps=[mart_models], retry_policy=policy,
              description="fct_order_line published month by month to a Delta table")
    def published_mart(context) -> None:
        con = mde.connect(db)
        try:
            rows = {}
            for m in MONTHS:
                _maybe_fail(workdir, m)
                rows[m] = publish_month(con, lake, m)
        finally:
            con.close()
        from deltalake import DeltaTable

        context.add_output_metadata({"rows": sum(rows.values()), "delta_version": DeltaTable(str(lake)).version()})

    return [sources, mart_models, published_mart]


def run(workdir: Path, inst, retries: int = 0):
    import dagster as dg

    quiet = {"loggers": {"console": {"config": {"log_level": "ERROR"}}}}
    return dg.materialize(assets(workdir, retries), instance=inst, raise_on_error=False, run_config=quiet)


def run_history(inst) -> list[tuple[str, str]]:
    """(run id prefix, status) for every run, oldest first."""
    runs = sorted(inst.get_runs(), key=lambda r: inst.get_run_stats(r.run_id).start_time or 0)
    return [(r.run_id[:8], r.status.value) for r in runs]


def step_events(inst, run_id: str) -> list[str]:
    keep = {"STEP_FAILURE", "STEP_UP_FOR_RETRY", "STEP_RESTARTED", "STEP_SUCCESS"}
    out = []
    for e in inst.all_logs(run_id):
        if e.is_dagster_event and e.dagster_event.event_type_value in keep:
            out.append(f"{e.dagster_event.step_key}: {e.dagster_event.event_type_value}")
    return out
