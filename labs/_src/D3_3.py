# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["duckdb>=2.0", "numpy>=2", "dbt-core>=1.12", "dbt-duckdb>=1.11", "pyyaml>=6"]
# ///
# %% [markdown]
# # Lab 3.3 · Write a contract and break it on purpose
#
# Day 3 · Session 3 (Open contract standards) · 40 min · entry lab, graded · AI-tutor: an
# assistant may explain, it does not write your contract.
#
# The finance lead and the data engineer agree what `mart_margin_monthly` promises. You write that
# agreement as a contract in the Open Data Contract Standard (ODCS, v3.2.0), compile it into tests
# that run in every dbt build, and then apply a change the producer has proposed, to watch the
# build refuse it. The compiler is `labs/contract.py`, this course's own small tool.
# This is a graded lab: your trainer marks your run and asks you to explain one step of your own code.
#
# **Tasks**
# - [ ] 1 · Read the finance lead's requirements (4 min)
# - [ ] 2 · Write the contract: schema, types, keys and classification (12 min)
# - [ ] 3 · Add two quality rules (6 min)
# - [ ] 4 · Compile the contract to tests and build green (6 min)
# - [ ] 5 · Apply the seeded breaking change and read the failure (8 min)
# - [ ] 6 · Write what the producer must do instead (4 min)
# - [ ] ✱ Stretch · Make a compatible change, an added column, and show that the contract still passes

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
import contract, mde, ref

W = mde.work("lab33")
DB = W / "warehouse.duckdb"
ref.build_sources(DB)
PROJ = mde.dbt_project(W)  # the reference star schema of Lab 3.2
contract.drop_model_entry(PROJ / "models/marts/_marts.yml", "mart_margin_monthly")  # the contract will own it
MART = PROJ / "models/marts/mart_margin_monthly.sql"
ORIGINAL = MART.read_text(encoding="utf-8")


def build():
    res = mde.dbt(PROJ, "build", "--target", "dev", db=DB)
    bad = [(n, s) for n, s in mde.dbt_results(res) if s not in ("success", "pass")]
    print("build", "succeeded" if res.success else "FAILED", "| not passing:", bad or "none")
    return res, bad


res, _ = build()
con = mde.connect(DB)
con.sql("SELECT column_name, data_type FROM information_schema.columns WHERE table_schema = 'dev' AND table_name = 'mart_margin_monthly' ORDER BY ordinal_position").show()
con.close()

# %% [markdown]
# ## 1 · The finance lead's requirements
#
# > I read `mart_margin_monthly` every month. I need one row per month and branch: the month as
# > text `YYYY-MM`, the branch code, the number of lines, net revenue, cost and margin to the
# > cent, and the margin as a percent. None of these may be empty, and a month and branch never
# > appear twice. The table is never empty. Margin can never be more than net revenue: if it is,
# > a cost went missing. The figures are internal and commercially sensitive, and no column holds
# > anything about a person. If you rename or retype a column, my workbook breaks: tell me first.
#
# The built table's column types are printed above: they are the `physicalType` values.

# %% [markdown]
# ## 2 and 3 · The contract
#
# Write the contract in YAML. Required at the top: `apiVersion: v3.2.0`, `kind: DataContract`,
# `id`, `version`, `status`, and `schema`, a list with one object for the table
# (`name: mart_margin_monthly`). Each of its `properties` has `name`, `logicalType` (`string`,
# `integer`, `number`, ...), `physicalType` (the DuckDB type), `required`, `classification`, and
# for the key `primaryKey: true` with `primaryKeyPosition`. Use the course's scheme for
# classification (`public`, `restricted`, `secret`, `top-secret`).
#
# Then two quality rules on the table (`quality:` under the schema object): one `type: library`
# rule with `metric: rowCount`, and one `type: sql` rule whose `query` returns a single number,
# with `${object}` where the table goes. Each compares with `mustBe`, `mustBeGreaterThan` or
# another `mustBe...` keyword.

# %%
# ✏️ Exercise: the contract, as YAML text
def contract_yaml() -> str:
    # BEGIN SOLUTION
    return """
apiVersion: v3.2.0
kind: DataContract
id: dd201-mart-margin-monthly
name: Monthly margin by branch
version: 1.0.0
status: active
domain: finance
description:
  purpose: Net revenue, cost and margin of completed order lines by month and branch, for the finance lead.
  usage: Read monthly by finance; renaming or retyping a column breaks the finance workbook.
schema:
  - name: mart_margin_monthly
    physicalName: mart_margin_monthly
    physicalType: table
    logicalType: object
    properties:
      - {name: month, logicalType: string, physicalType: VARCHAR, required: true, primaryKey: true, primaryKeyPosition: 1, classification: restricted, description: Month of the order date, YYYY-MM}
      - {name: branch_code, logicalType: string, physicalType: VARCHAR, required: true, primaryKey: true, primaryKeyPosition: 2, classification: restricted}
      - {name: lines, logicalType: integer, physicalType: BIGINT, required: true, classification: restricted}
      - {name: net_revenue, logicalType: number, physicalType: "DECIMAL(38,2)", required: true, classification: restricted, criticalDataElement: true}
      - {name: cost, logicalType: number, physicalType: "DECIMAL(38,2)", required: true, classification: restricted}
      - {name: margin, logicalType: number, physicalType: "DECIMAL(38,2)", required: true, classification: restricted, criticalDataElement: true}
      - {name: margin_pct, logicalType: number, physicalType: DOUBLE, required: true, classification: restricted}
    quality:
      - name: never_empty
        type: library
        metric: rowCount
        mustBeGreaterThan: 0
      - name: margin_within_revenue
        type: sql
        description: A margin above net revenue means a cost went missing.
        query: SELECT count(*) FROM ${object} WHERE margin > net_revenue
        mustBe: 0
"""
    # END SOLUTION


# %%
done = True
try:
    TEXT = contract_yaml()
except NotImplementedError:
    done = False
    print("exercise not done yet: nothing to compile")
if done:
    doc = contract.load(TEXT)
    problems = contract.validate(doc)
    print("problems:", problems or "none")
    props = sorted((p["name"], p["logicalType"], str(p["physicalType"]).upper(), bool(p.get("required")))
                   for p in doc["schema"][0]["properties"])
    mde.check("lab33_schema", props)
    (W / "contract.odcs.yaml").write_text(TEXT.strip() + "\n", encoding="utf-8")

# %% [markdown]
# ## 4 · Compile and build
#
# The compiler writes a properties file for the model and one test per rule into the project.
# Read one of the tests it wrote, then build.

# %%
if done:
    files = contract.compile_to_dbt(doc, PROJ)
    print([f.relative_to(PROJ).as_posix() for f in files])
    print((PROJ / "tests/contract_mart_margin_monthly_schema.sql").read_text(encoding="utf-8"))
    res, bad = build()
    mde.check("lab33_green", [res.success, bad])

# %% [markdown]
# ## 5 · The producer's change
#
# The producer proposes `labs/changes/mart_margin_monthly_v2.sql` (read it). Put it in place of
# the model and build again. Which tests stop it, and what do they print?

# %%
print((mde.LABS / "changes/mart_margin_monthly_v2.sql").read_text(encoding="utf-8"))
shutil.copy(mde.LABS / "changes/mart_margin_monthly_v2.sql", MART)
if done:
    res, bad = build()
    schema_failed = any(n == "contract_mart_margin_monthly_schema" for n, _ in bad)
    mde.check("lab33_break", [res.success, schema_failed])
    con = mde.connect(DB)
    sql = (PROJ / "target/compiled/mart/tests/contract_mart_margin_monthly_schema.sql").read_text(encoding="utf-8")
    con.sql("USE dev")
    print(con.sql(sql.split("\n", 1)[1]).fetchall())
    con.close()
MART.write_text(ORIGINAL, encoding="utf-8")  # the change is refused: put the agreed model back

# %% [markdown]
# ## 6 · What the producer must do
#
# ✏️ *Write the reply to the producer: what the contract allows them to do now (hint: the
# stretch), and how a breaking change is released instead (a new major version of the contract,
# both versions served for a while, the finance lead told first).*
#
# ## Check yourself
#
# 1. The build failed. Who found out first, and who would have found out without the contract?
# <details><summary>Answer</summary>The producer, in their own build, before anything shipped. Without the contract the
# finance lead would have found out when the workbook broke.</details>
#
# 2. Why is an added column allowed and a renamed one not?
# <details><summary>Answer</summary>A reader of the old columns is unaffected by a new one. A rename removes a column a
# reader depends on: for them it is a deletion.</details>
#
# 3. Where does classification go, and what does it do here?
# <details><summary>Answer</summary>On each property of the contract. The compiler copies it into the model's
# documentation; it tells readers and reviewers how the column must be handled. It is not a test.</details>
#
# **Carry forward:** the capstone contract covers the same mart and adds the customer dimension's
# classification.

# %% [markdown]
# ## ✱ Stretch · A compatible change
#
# `labs/changes/mart_margin_monthly_v1_1.sql` adds a column and changes nothing else. Apply it and
# build: the contract still passes. Add the column to the contract as a minor version (1.1.0).

# %%
# ✏️ Stretch: apply the compatible change and return the build result
def compatible():
    # BEGIN SOLUTION
    shutil.copy(mde.LABS / "changes/mart_margin_monthly_v1_1.sql", MART)
    res, bad = build()
    MART.write_text(ORIGINAL, encoding="utf-8")
    return res.success, bad
    # END SOLUTION


# %%
try:
    print(compatible() if done else "the contract is not written yet")
except NotImplementedError:
    print("stretch not done")
