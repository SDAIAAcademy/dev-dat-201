# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["duckdb>=2.0", "numpy>=2", "dbt-core>=1.12", "dbt-duckdb>=1.11", "pyyaml>=6"]
# ///
# %% [markdown]
# # Lab 3.4 · Review an agent-written model
#
# Day 3 · Session 4 (Verifying agent-written transformations) · 25 min · an addition to the
# entry's lab lines · AI-tutor: an assistant may explain, it does not write your review.
#
# A coding agent proposed a new version of `fct_order_line` (`labs/review/fct_order_line_agent.sql`)
# with the message "all existing tests pass on my machine". You put it through the same gates as
# any change: the tests, a reconciliation against the reference fact, and a test for what the
# existing tests do not cover. Then you decide: accept, fix or reject.
#
# **Tasks**
# - [ ] 1 · Read the agent's model and its claim (4 min)
# - [ ] 2 · Build it with the existing tests (5 min)
# - [ ] 3 · Reconcile it against the reference fact (6 min)
# - [ ] 4 · Write the missing test (6 min)
# - [ ] 5 · Write the review decision (4 min)
# - [ ] ✱ Stretch · Ask an assistant to fix the model, then put its fix through the same review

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
import mde, ref

W = mde.work("lab34")
DB = W / "warehouse.duckdb"
ref.build_sources(DB)
PROJ = mde.dbt_project(W)
FCT = PROJ / "models/marts/fct_order_line.sql"
REFERENCE = FCT.read_text(encoding="utf-8")
AGENT = (mde.LABS / "review/fct_order_line_agent.sql").read_text(encoding="utf-8")


def build(target):
    res = mde.dbt(PROJ, "build", "--target", target, db=DB)
    bad = sorted((n, s) for n, s in mde.dbt_results(res) if s not in ("success", "pass"))
    print(f"{target}: build", "succeeded" if res.success else "FAILED", "| not passing:", bad or "none")
    return res, bad


build("prod")  # the reference fact, in schema prod, to compare against
print(AGENT)

# %% [markdown]
# ## 1 · Read it
#
# ✏️ *Before running anything: list what the agent changed against the reference model
# (`labs/mart/models/marts/fct_order_line.sql`), join by join. Which changes alter what a row
# means?*
#
# ## 2 · The existing tests
#
# Put the agent's model in place and build it in development.

# %%
FCT.write_text(AGENT, encoding="utf-8")
res, bad = build("dev")
mde.check("lab34_tests", [n for n, _ in bad])

# %% [markdown]
# ## 3 · Reconcile against the reference
#
# Compare `dev.fct_order_line` (the agent's) with `prod.fct_order_line` (the reference): rows,
# distinct `order_line_id`, and, **on one row per line** so that duplicates do not hide anything
# else, total net revenue and total margin.

# %%
# ✏️ Exercise: reconcile(schema) -> (rows, distinct lines, revenue on distinct lines, margin on distinct lines)
def reconcile(schema: str) -> tuple:
    # BEGIN SOLUTION
    c = mde.connect(DB)
    try:
        return mde.one(c, f"""
            WITH one AS (SELECT * FROM {schema}.fct_order_line
                         QUALIFY row_number() OVER (PARTITION BY order_line_id ORDER BY customer_sk) = 1)
            SELECT (SELECT count(*) FROM {schema}.fct_order_line), count(*), sum(net_revenue), sum(margin) FROM one""")
    finally:
        c.close()
    # END SOLUTION


# %%
try:
    agent, reference = reconcile("dev"), reconcile("prod")
    for name, a, r in zip(["rows", "distinct lines", "revenue", "margin"], agent, reference):
        print(f"{name:15} agent {a!s:>16}   reference {r!s:>16}   {'same' if a == r else 'DIFFERENT'}")
    mde.check("lab34_reconcile", [agent, reference])
except NotImplementedError:
    print("exercise not done yet")

# %% [markdown]
# Two defects are now visible. The third passes the tests and keeps every total right. The
# finance lead reads the mart **by month**.
#
# ## 4 · The missing test
#
# Write a singular dbt test that returns the rows of `fct_order_line` whose `month` is not the
# month of their order date. It must pass on the reference model and fail on the agent's.

# %%
# ✏️ Exercise: the SQL of tests/assert_month_is_order_month.sql
def month_test() -> str:
    # BEGIN SOLUTION
    return """
-- The month a line is reported in is the month it was ordered, whatever its later changes.
select order_line_id, order_date, month
from {{ ref('fct_order_line') }}
where month <> strftime(order_date, '%Y-%m')
"""
    # END SOLUTION


# %%
try:
    (PROJ / "tests/assert_month_is_order_month.sql").write_text(month_test().strip() + "\n", encoding="utf-8")
    res_agent, bad_agent = build("dev")
    FCT.write_text(REFERENCE, encoding="utf-8")
    res_ref, bad_ref = build("prod")
    caught = ("assert_month_is_order_month" in [n for n, _ in bad_agent], res_ref.success)
    print("fails on the agent's model, passes on the reference:", caught)
    mde.check("lab34_missing_test", caught)
except NotImplementedError:
    print("exercise not done yet")
    FCT.write_text(REFERENCE, encoding="utf-8")

# %% [markdown]
# ## 5 · The decision
#
# ✏️ *Write the review as you would post it on the pull request: the decision (accept, fix or
# reject), each defect with the evidence that shows it (a failing test, a reconciliation figure,
# the new test), and what the agent's claim "all existing tests pass" was worth.*
#
# ## Check yourself
#
# 1. The agent said all tests passed. Were the tests wrong?
# <details><summary>Answer</summary>The tests were incomplete, not wrong: one defect is caught by them, one only by a
# reconciliation, one by neither. "Tests pass" says nothing about what the tests do not cover.</details>
#
# 2. Why reconcile on one row per line?
# <details><summary>Answer</summary>A fan-out inflates every sum, which hides a second defect in the same sums. Removing
# the duplicates first separates the two.</details>
#
# 3. You found the defects. Should you fix the model yourself?
# <details><summary>Answer</summary>Either fix and say so, or reject with the evidence. Either way the new test stays in
# the project, so the defect cannot come back.</details>
#
# **Carry forward:** the capstone defence asks you to show one piece of agent-written code you
# reviewed, and what you changed.

# %% [markdown]
# ## ✱ Stretch · The agent's fix
#
# Give an assistant the agent's model, your three findings and the reference staging columns, and
# ask for a corrected model. Save its answer as `review/fct_order_line_fixed.sql` in the work
# folder and run it through steps 2 to 4. Did it fix all three, and did it change anything else?

# %%
FIXED = W / "review" / "fct_order_line_fixed.sql"
print("put the assistant's model in", mde.rel(FIXED), "and run steps 2 to 4 on it" if not FIXED.exists() else "found")
