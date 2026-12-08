# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["duckdb>=2.0", "numpy>=2", "dbt-core>=1.12", "dbt-duckdb>=1.11", "pyyaml>=6"]
# ///
# %% [markdown]
# # Lab 3.2 · Star schema as tested transformations
#
# Day 3 · Session 2 (Tests, environments and state-aware builds) · 45 min · entry lab, graded ·
# AI-tutor: an assistant may explain, it does not write your code.
#
# The staging models and the three dimensions are written. You write the fact at the grain you
# declared in Lab 3.1 and the monthly mart for the finance lead as dbt models, add the tests that
# would catch a lost or doubled line, build against development and then production, rebuild only
# what changed, and read the lineage dbt generates. dbt runs inside this notebook.
# The graded version of this lab is a variant your trainer hands out: this notebook is the practice.
#
# **Tasks**
# - [ ] 1 · Read the staging models and the dimensions (5 min)
# - [ ] 2 · Write fct_order_line at the declared grain (12 min)
# - [ ] 3 · Write mart_margin_monthly for the finance lead (6 min)
# - [ ] 4 · Add column tests and a reconciliation test (9 min)
# - [ ] 5 · Build development, then production, then rebuild only what changed (8 min)
# - [ ] 6 · Generate documentation and list the fact's lineage (5 min)
# - [ ] ✱ Stretch · Add a check that warns when a month's margin moves by more than 5 percent between two builds, and say why it should warn rather than fail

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

import json, shutil
import yaml
import mde, ref

W = mde.work("lab32")
DB = W / "warehouse.duckdb"
ref.build_sources(DB)  # schema src: the staged sources of Day 2
YOURS = ["models/marts/fct_order_line.sql", "models/marts/mart_margin_monthly.sql", "models/marts/_marts.yml",
         "tests/assert_fct_reconciles_to_staging.sql", "tests/assert_mart_matches_fct.sql"]
PROJ = mde.dbt_project(W, remove=tuple(YOURS))
# the dimensions keep their tests; the fact's and the mart's are yours to write
(PROJ / "models/marts/_dims.yml").write_text(yaml.safe_dump({"version": 2, "models": [
    {"name": d, "columns": [{"name": k, "data_tests": ["unique", "not_null"]}]}
    for d, k in [("dim_supplier", "supplier_sk"), ("dim_customer", "customer_sk"), ("dim_item", "item_code")]]},
    sort_keys=False), encoding="utf-8")


def write(rel: str, text: str):
    p = PROJ / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text.strip() + "\n", encoding="utf-8", newline="\n")


def build(*args, target="dev"):
    res = mde.dbt(PROJ, "build", "--target", target, *args, db=DB)
    for node, status in mde.dbt_results(res):
        if status not in ("success", "pass"):
            print(f"  {status:6} {node}")
    print("build", "succeeded" if res.success else "FAILED", f"({len(mde.dbt_results(res))} nodes)")
    return res


print(sorted(p.relative_to(PROJ).as_posix() for p in PROJ.rglob("*.sql")))

# %% [markdown]
# ## 1 · What you build on
#
# Build the staging models and the dimensions in development and look at their columns. Note
# which dimensions are type 2 (`valid_from`, `valid_to`) and what their surrogate keys are.

# %%
build("--select", "staging", "dim_item", "dim_supplier", "dim_customer", "dim_date")
con = mde.connect(DB)
for t in ["stg_order_lines", "stg_items", "stg_cost_history", "dim_supplier", "dim_customer"]:
    cols = [r[0] for r in con.sql(f"SELECT column_name FROM information_schema.columns WHERE table_schema = 'dev' AND table_name = '{t}' ORDER BY ordinal_position").fetchall()]
    print(f"{t:18}", cols)
con.close()

# %% [markdown]
# ## 2 · The fact
#
# `fct_order_line`: one row per order line (`stg_order_lines`), with the item's primary supplier
# (`stg_items.supplier_code`), the cost valid on the order date (`stg_cost_history`), the supplier
# and customer **versions** valid on the order date (`dim_supplier.supplier_sk`,
# `dim_customer.customer_sk`), and the columns `order_line_id, order_id, line_no, order_date,
# month ('YYYY-MM'), branch_code, item_code, supplier_code, status, supplier_sk, customer_sk, qty,
# unit_price, discount_pct, net_revenue, unit_cost, cost, margin`. `cost` and `margin` are
# `decimal(18, 2)`. Use `{{ ref('...') }}` for every model you read. The staging tables close
# their open versions with `9999-12-31`.

# %%
# ✏️ Exercise: the SQL of models/marts/fct_order_line.sql
def fct_sql() -> str:
    # BEGIN SOLUTION
    return """
-- Grain: one row per order line (its latest version).
-- Cost: the primary supplier's cost valid on the order date, never today's price list.
with lines as (
    select l.*, i.supplier_code
    from {{ ref('stg_order_lines') }} l
    join {{ ref('stg_items') }} i using (item_code)
)
select
    l.order_line_id, l.order_id, l.line_no, l.order_date,
    strftime(l.order_date, '%Y-%m')                              as month,
    l.branch_code, l.item_code, l.supplier_code, l.status,
    s.supplier_sk, c.customer_sk,
    l.qty, l.unit_price, l.discount_pct, l.net_revenue,
    k.unit_cost,
    cast(l.qty * k.unit_cost as decimal(18, 2))                  as cost,
    cast(l.net_revenue - l.qty * k.unit_cost as decimal(18, 2))  as margin
from lines l
left join {{ ref('stg_cost_history') }} k
       on k.supplier_code = l.supplier_code and k.item_code = l.item_code
      and l.order_date >= k.valid_from and l.order_date < k.valid_to
left join {{ ref('dim_supplier') }} s
       on s.supplier_code = l.supplier_code
      and l.order_date >= s.valid_from and l.order_date < s.valid_to
left join {{ ref('dim_customer') }} c
       on c.customer_key = l.customer_key
      and l.order_date >= c.valid_from and l.order_date < c.valid_to
"""
    # END SOLUTION


# %% [markdown]
# ## 3 · The mart
#
# The finance lead's table: completed lines only, by `month` and `branch_code`, with `lines`,
# `net_revenue`, `cost`, `margin` and `margin_pct` (percent of net revenue, two decimals).

# %%
# ✏️ Exercise: the SQL of models/marts/mart_margin_monthly.sql
def mart_sql() -> str:
    # BEGIN SOLUTION
    return """
-- What the finance lead asked for: completed lines only, by month and branch.
select month, branch_code,
       count(*)                                    as lines,
       sum(net_revenue)                            as net_revenue,
       sum(cost)                                   as cost,
       sum(margin)                                 as margin,
       round(100.0 * sum(margin) / sum(net_revenue), 2) as margin_pct
from {{ ref('fct_order_line') }}
where status = 'completed'
group by month, branch_code
"""
    # END SOLUTION


# %% [markdown]
# ## 4 · Tests and documentation
#
# Write `models/marts/_marts.yml`: a description for both models and their key columns; on the
# fact, `unique` and `not_null` on the grain, `not_null` on `unit_cost`, `supplier_sk` and
# `customer_sk`, `accepted_values` on `status` (completed, cancelled, returned) and
# `relationships` from `supplier_sk` to `dim_supplier`. In this dbt version a generic test's
# arguments go under `arguments:`. Then one singular test: the fact keeps every completed
# line and its revenue, compared with `stg_order_lines`; it returns a row only when they differ.

# %%
# ✏️ Exercise: (the YAML of models/marts/_marts.yml, the SQL of tests/assert_fct_reconciles_to_staging.sql)
def tests() -> tuple[str, str]:
    # BEGIN SOLUTION
    yml = """
version: 2
models:
  - name: fct_order_line
    description: One row per order line with its net revenue, the cost valid on the order date and its margin.
    columns:
      - name: order_line_id
        description: The grain. One row per order line.
        data_tests: [unique, not_null]
      - name: status
        data_tests:
          - accepted_values:
              arguments:
                values: ["completed", "cancelled", "returned"]
      - name: unit_cost
        description: The primary supplier's cost valid on the order date.
        data_tests: [not_null]
      - name: supplier_sk
        description: The supplier version valid on the order date.
        data_tests:
          - not_null
          - relationships:
              arguments:
                to: ref('dim_supplier')
                field: supplier_sk
      - name: customer_sk
        description: The pseudonymised customer version valid on the order date.
        data_tests: [not_null]
  - name: mart_margin_monthly
    description: Net revenue, cost and margin of completed lines by month and branch, for the finance lead.
    columns:
      - name: month
        data_tests: [not_null]
"""
    recon = """
-- The fact keeps every completed line and its revenue: no line lost, none doubled by a join.
select 'fact differs from staging' as problem
from (select count(*) n, sum(net_revenue) r from {{ ref('fct_order_line') }} where status = 'completed') f,
     (select count(*) n, sum(net_revenue) r from {{ ref('stg_order_lines') }} where status = 'completed') s
where f.n <> s.n or f.r <> s.r
"""
    return yml, recon
    # END SOLUTION


# %%
def figures(schema):
    c = mde.connect(DB)
    try:
        fct = mde.one(c, f"SELECT count(*), sum(margin) FROM {schema}.fct_order_line")
        mart = c.sql(f"SELECT month, branch_code, lines, margin FROM {schema}.mart_margin_monthly ORDER BY ALL").fetchall()
    finally:
        c.close()
    return fct, mart


done = True
try:
    write("models/marts/fct_order_line.sql", fct_sql())
    write("models/marts/mart_margin_monthly.sql", mart_sql())
    y, r = tests()
    write("models/marts/_marts.yml", y)
    write("tests/assert_fct_reconciles_to_staging.sql", r)
except NotImplementedError:
    done = False
    print("exercises not done yet: copying the reference models to continue")
    for rel in YOURS:
        shutil.copy(mde.LABS / "mart" / rel, PROJ / rel)
    shutil.copy(mde.LABS / "mart/models/marts/_marts.yml", PROJ / "models/marts/_marts.yml")
    (PROJ / "models/marts/_dims.yml").unlink()

# %% [markdown]
# ## 5 · Development, production, then only what changed
#
# Build everything in development (`--target dev`, schema `dev`). When it is green, build
# production (`--target prod`). Keep production's `manifest.json` as the state. Then change the
# mart (round `margin_pct` to one decimal) and rebuild with `--select state:modified+`: dbt
# compares the project with that state and builds only the changed model and what depends on it.

# %%
res_dev = build(target="dev")
fct_dev, mart_dev = figures("dev")
print("fact rows and margin:", fct_dev)
if done:
    mde.check("lab32_fact", fct_dev)
    mde.check("lab32_mart", mart_dev)

# %%
res_prod = build(target="prod")
STATE = W / "state"
STATE.mkdir(exist_ok=True)
shutil.copy(PROJ / "target" / "manifest.json", STATE / "manifest.json")
mart_file = PROJ / "models/marts/mart_margin_monthly.sql"
mart_file.write_text(mart_file.read_text(encoding="utf-8").replace("sum(net_revenue), 2)", "sum(net_revenue), 1)"), encoding="utf-8")


# %%
# ✏️ Exercise: rebuild_changed() -> the dbt result of a production build of only what changed
def rebuild_changed():
    # BEGIN SOLUTION
    return build("--select", "state:modified+", "--state", str(STATE), target="prod")
    # END SOLUTION


# %%
try:
    res = rebuild_changed()
    rebuilt = sorted(n for n, _ in mde.dbt_results(res) if not n.startswith(("unique_", "not_null_", "accepted_", "relationships_", "assert_")))
    print("models rebuilt:", rebuilt)
    mde.check("lab32_modified", rebuilt)
except NotImplementedError:
    print("exercise not done yet")

# %% [markdown]
# ## 6 · Documentation and lineage
#
# `dbt docs generate` writes `target/manifest.json` and `catalog.json`, and the documentation
# site (`dbt docs serve` would show it; here you read the files). From the manifest's
# `parent_map`, list everything `fct_order_line` is built from, models and sources, all the way up.

# %%
docs = mde.dbt(PROJ, "docs", "generate", "--target", "prod", db=DB)
print("docs generated:", docs.success, "| files:", sorted(p.name for p in (PROJ / "target").glob("*.json")))
manifest = json.loads((PROJ / "target" / "manifest.json").read_text(encoding="utf-8"))


# %%
# ✏️ Exercise: lineage(node_name) -> sorted names of every model and source upstream of the node
def lineage(name: str) -> list[str]:
    # BEGIN SOLUTION
    pm = manifest["parent_map"]
    start = next(k for k in pm if k.startswith("model.") and k.endswith("." + name))
    seen, todo = set(), [start]
    while todo:
        for p in pm.get(todo.pop(), []):
            if p not in seen:
                seen.add(p)
                todo.append(p)
    return sorted(p.split(".")[-1] for p in seen)
    # END SOLUTION


# %%
try:
    up = lineage("fct_order_line")
    print(up)
    mde.check("lab32_lineage", up)
except NotImplementedError:
    print("exercise not done yet")

# %% [markdown]
# ## Check yourself
#
# 1. The reconciliation test failed after you added the customer join. What happened?
# <details><summary>Answer</summary>The join matched more than one customer version for some lines, a fan-out: the
# validity condition on the order date is missing or wrong.</details>
#
# 2. Why build development before production when the code is the same?
# <details><summary>Answer</summary>Development is where a failing test costs nothing: production readers never see a
# half-built or wrong table. The same project, a different target and schema.</details>
#
# 3. `state:modified+` rebuilt the mart and nothing else. What would it rebuild if you changed
# `stg_items`?
# <details><summary>Answer</summary>The staging model and everything downstream of it: `dim_item`, the fact and the
# mart, with their tests.</details>
#
# **Carry forward:** Lab 3.3 writes the contract for `mart_margin_monthly`; the capstone's dbt
# project starts from this one.

# %% [markdown]
# ## ✱ Stretch · A warning, not a failure
#
# Keep the previous build's mart as `prod.mart_margin_monthly_previous`, then add a singular test
# with `config(severity='warn')` that returns months and branches whose margin moved by more than
# 5 percent. Why a warning?

# %%
# ✏️ Stretch: add the warning test and run it
def margin_move_warning():
    # BEGIN SOLUTION
    c = mde.connect(DB)
    c.sql("CREATE OR REPLACE TABLE prod.mart_margin_monthly_previous AS SELECT * REPLACE (margin * 0.9 AS margin) FROM prod.mart_margin_monthly WHERE month = '2026-02'")
    c.close()
    write("tests/warn_margin_moved.sql", """
{{ config(severity='warn') }}
-- A large move may be a real business change or a broken input: a person should look, the build should not stop.
select n.month, n.branch_code, p.margin as previous, n.margin as now
from {{ ref('mart_margin_monthly') }} n
join {{ target.schema }}.mart_margin_monthly_previous p using (month, branch_code)
where abs(n.margin - p.margin) > 0.05 * abs(p.margin)
""")
    res = mde.dbt(PROJ, "test", "--select", "warn_margin_moved", "--target", "prod", db=DB)
    return mde.dbt_results(res)
    # END SOLUTION


# %%
try:
    print(margin_move_warning())
except NotImplementedError:
    print("stretch not done")
