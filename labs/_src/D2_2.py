# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["duckdb>=2.0", "numpy>=2"]
# ///
# %% [markdown]
# # Lab 2.2 · Incremental API and change-feed loads with history
#
# Day 2 · Session 2 (Change data capture, merge and slowly changing dimensions) · 45 min · entry
# lab, graded · AI-tutor: an assistant may explain, it does not write your code.
#
# Procurement offers two sources. The supplier API returns suppliers changed since a date, ten at
# a time, with a cursor to the next page. The cost database publishes a change feed: every insert,
# update and delete of a supplier's item cost, numbered by a log sequence number (`lsn`). You load
# both incrementally into type 2 history, then run every load again and prove nothing changed.
# This is a graded lab: your trainer marks your run and asks you to explain one step of your own code.
#
# **Tasks**
# - [ ] 1 · Page through the API and store the watermark (9 min)
# - [ ] 2 · Merge suppliers as type 2 history (9 min)
# - [ ] 3 · Apply the cost feed in log order, once (10 min)
# - [ ] 4 · Repeat every load and compare counts and history (8 min)
# - [ ] 5 · Write the run log (5 min)
# - [ ] 6 · Find what the monthly API loads could not see (4 min)
# - [ ] ✱ Stretch · Handle the rate limit the API returns on one request with a wait and a retry, and log it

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

import json, urllib.request
import mde, ref

mde.ensure_data()
W = mde.work("lab22")
con = mde.connect(W / "history.duckdb")
con.sql("""
    CREATE TABLE supplier_history (supplier_code VARCHAR, region VARCHAR, payment_terms_days INTEGER,
        tier VARCHAR, row_hash VARCHAR, valid_from TIMESTAMP, valid_to TIMESTAMP, is_current BOOLEAN);
    CREATE TABLE cost_history (supplier_code VARCHAR, item_code VARCHAR, unit_cost DECIMAL(12, 2),
        valid_from TIMESTAMP, valid_to TIMESTAMP, is_current BOOLEAN);
    CREATE TABLE load_state (source VARCHAR PRIMARY KEY, watermark VARCHAR);
""")
api = mde.SupplierAPI()  # a real HTTP server on this machine; closed at the end of the notebook
LOADS = ref.SUPPLIER_LOADS  # the three month-end runs: what the API shows at each
FEED = sorted((mde.RAW / "cost_feed").glob("cost_feed_*.jsonl"))
print("API at", api.base_url, "| month-end loads:", LOADS, "| feed files:", [f.name for f in FEED])


def get_page(url: str) -> dict:
    """One plain GET, no retry (the stretch adds one)."""
    with urllib.request.urlopen(url, timeout=10) as r:
        return json.loads(r.read().decode())


api.set_now(LOADS[0])
print(json.dumps(get_page(f"{api.base_url}/suppliers?limit=2"), indent=1)[:700])

# %% [markdown]
# ## 1 · Every page, then the watermark
#
# `GET /suppliers?limit=10&updated_since=<watermark>&cursor=<cursor>` returns
# `{"data": [...], "next_cursor": ...}`; `next_cursor` is null on the last page. Collect every
# page. The new watermark is the largest `updated_at` you received; an empty watermark means
# "everything".

# %%
# ✏️ Exercise: fetch_all(since) -> list of supplier records from every page
def fetch_all(since: str) -> list[dict]:
    # BEGIN SOLUTION
    rows, cursor = [], None
    while True:
        url = f"{api.base_url}/suppliers?limit=10&updated_since={since}"
        if cursor:
            url += f"&cursor={cursor}"
        body = get_page(url)
        rows += body["data"]
        cursor = body["next_cursor"]
        if not cursor:
            return rows
    # END SOLUTION


# %%
try:
    first = fetch_all("")
    wm = max(r["updated_at"] for r in first)
    print(len(first), "suppliers on", api.requests, "requests; watermark", wm)
    mde.check("lab22_first_fetch", [len(first), wm])
except NotImplementedError:
    print("exercise not done yet")

# %% [markdown]
# ## 2 · Merge as type 2
#
# For each fetched supplier, hash the tracked fields (`region`, `payment_terms_days`, `tier`).
# - Same hash as the current version: nothing to do.
# - Different hash: close the current version (`valid_to` = the record's `updated_at`,
#   `is_current` false) and insert the new one, valid from its `updated_at`.
# - Never seen: insert it valid from `2000-01-01`, because the API keeps no history and this is
#   the only version you know.
#
# Then store the watermark in `load_state` under `supplier_api`. Return the versions inserted.

# %%
# ✏️ Exercise: supplier_load(con) -> versions inserted, using the stored watermark
def supplier_load(con) -> int:
    # BEGIN SOLUTION
    wm = mde.one(con, "SELECT watermark FROM load_state WHERE source = 'supplier_api'")
    rows = fetch_all(wm[0] if wm else "")
    if not rows:
        return 0
    con.sql("CREATE OR REPLACE TEMP TABLE incoming (supplier_code VARCHAR, region VARCHAR, payment_terms_days INTEGER, tier VARCHAR, updated_at TIMESTAMP)")
    con.executemany("INSERT INTO incoming VALUES (?, ?, ?, ?, ?)",
                    [(r["supplier_code"], r["region"], r["payment_terms_days"], r["tier"], r["updated_at"]) for r in rows])
    con.sql("""
        CREATE OR REPLACE TEMP TABLE changed AS
        SELECT i.*, md5(concat_ws('|', i.region, i.payment_terms_days, i.tier)) AS row_hash,
               h.supplier_code IS NULL AS first_seen
        FROM incoming i LEFT JOIN supplier_history h ON h.supplier_code = i.supplier_code AND h.is_current
        WHERE h.row_hash IS DISTINCT FROM md5(concat_ws('|', i.region, i.payment_terms_days, i.tier));
        UPDATE supplier_history h SET valid_to = c.updated_at, is_current = false
        FROM changed c WHERE h.supplier_code = c.supplier_code AND h.is_current;
        INSERT INTO supplier_history
        SELECT supplier_code, region, payment_terms_days, tier, row_hash,
               CASE WHEN first_seen THEN TIMESTAMP '2000-01-01' ELSE updated_at END, NULL, true
        FROM changed;
    """)
    con.sql("INSERT OR REPLACE INTO load_state VALUES ('supplier_api', ?)", params=[max(r["updated_at"] for r in rows)])
    return mde.one(con, "SELECT count(*) FROM changed")[0]
    # END SOLUTION


# %%
done_suppliers = True
try:
    for now in LOADS:
        api.set_now(now)
        print(now[:10], "->", supplier_load(con), "versions inserted")
except NotImplementedError:
    done_suppliers = False
    print("exercise not done yet: loading with the reference merge to continue")
    con.sql("DELETE FROM load_state WHERE source = 'supplier_api'")
    ref.load_supplier_history(con, api)
sup = con.sql("SELECT count(*), count(*) FILTER (WHERE is_current) FROM supplier_history").fetchall()[0]
print("supplier_history rows, current:", sup)
if done_suppliers:
    mde.check("lab22_supplier_history", sup)
con.sql("""SELECT supplier_code, tier, payment_terms_days, valid_from, valid_to, is_current FROM supplier_history
           WHERE supplier_code IN (SELECT supplier_code FROM supplier_history WHERE NOT is_current)
           ORDER BY supplier_code, valid_from""").show()

# %% [markdown]
# ## 3 · Apply the change feed
#
# Each line of a feed file is one event: `lsn`, `op` (`r` snapshot read, `c` create, `u` update,
# `d` delete), `committed_at`, the `key` and the `after` image. Apply a file:
# - only events with `lsn` above the stored watermark (`cost_feed` in `load_state`), once each,
#   even if a line was delivered twice;
# - in `lsn` order: each event closes the key's current version at its `committed_at`;
# - a create, read or update opens a new version; a delete opens none.
#
# Return the number of new events applied.

# %%
for line in FEED[1].read_text(encoding="utf-8").splitlines()[:2]:
    print(line)


# %%
# ✏️ Exercise: apply_feed(con, path) -> events applied
def apply_feed(con, path: Path) -> int:
    # BEGIN SOLUTION
    wm = mde.one(con, "SELECT watermark FROM load_state WHERE source = 'cost_feed'")
    last = int(wm[0]) if wm else -1
    con.sql(f"""
        CREATE OR REPLACE TEMP TABLE ev AS
        SELECT DISTINCT lsn, op, CAST(committed_at AS TIMESTAMP) AS committed_at,
               key.supplier_code AS supplier_code, key.item_code AS item_code,
               CAST(after.unit_cost AS DECIMAL(12, 2)) AS unit_cost
        FROM read_json('{path.as_posix()}', format = 'newline_delimited')
        WHERE lsn > {last};
        UPDATE cost_history h SET valid_to = f.first_at, is_current = false
        FROM (SELECT supplier_code, item_code, min(committed_at) AS first_at FROM ev GROUP BY ALL) f
        WHERE h.supplier_code = f.supplier_code AND h.item_code = f.item_code AND h.is_current;
        INSERT INTO cost_history
        SELECT supplier_code, item_code, unit_cost, valid_from, valid_to, valid_to IS NULL FROM (
            SELECT *, committed_at AS valid_from,
                   lead(committed_at) OVER (PARTITION BY supplier_code, item_code ORDER BY lsn) AS valid_to
            FROM ev)
        WHERE op <> 'd';
    """)
    n = mde.one(con, "SELECT count(*) FROM ev")[0]
    if n:
        con.sql("INSERT OR REPLACE INTO load_state SELECT 'cost_feed', CAST(max(lsn) AS VARCHAR) FROM ev")
    return n
    # END SOLUTION


# %%
done_costs = True
try:
    for f in FEED:
        print(f.name, "->", apply_feed(con, f), "events applied")
except NotImplementedError:
    done_costs = False
    print("exercise not done yet: applying with the reference code to continue")
    con.sql("DELETE FROM load_state WHERE source = 'cost_feed'")
    ref.load_cost_history(con)
cost = con.sql("SELECT count(*), count(*) FILTER (WHERE is_current) FROM cost_history").fetchall()[0]
print("cost_history rows, current:", cost)
if done_costs:
    mde.check("lab22_cost_history", cost)


# %% [markdown]
# ## 4 · Run everything again
#
# A fingerprint of a table is its row count and a hash of its sorted rows. Take both tables'
# fingerprints, run every load again exactly as before, and compare.

# %%
def fingerprint(table: str):
    return mde.one(con, f"SELECT count(*), md5(string_agg(t::VARCHAR, ',' ORDER BY t::VARCHAR)) FROM {table} t")


before = [fingerprint("supplier_history"), fingerprint("cost_history")]
inserted = 0
for now in LOADS:
    api.set_now(now)
    inserted += supplier_load(con) if done_suppliers else ref.supplier_increment(con, api)
for f in FEED:
    inserted += apply_feed(con, f) if done_costs else ref.apply_cost_file(con, f)
after = [fingerprint("supplier_history"), fingerprint("cost_history")]
print("second run applied", inserted, "changes; histories identical:", before == after)
if done_suppliers and done_costs:
    mde.check("lab22_repeat", [inserted, before == after])

# %% [markdown]
# ## 5 · The run log
#
# Record what ran and what it left: per source the watermark and the history counts, the number
# of API requests, and the evidence of the repeat. No path of your computer goes in it.

# %%
# ✏️ Exercise: run_log() -> a dict you would hand to a colleague; it is written to work/lab22/run_log.json
def run_log() -> dict:
    # BEGIN SOLUTION
    state = dict(con.sql("SELECT source, watermark FROM load_state ORDER BY source").fetchall())
    return {"loads": {"supplier_api": {"month_ends": LOADS, "watermark": state.get("supplier_api"),
                                       "history_rows": sup[0], "current": sup[1]},
                      "cost_feed": {"files": [f.name for f in FEED], "watermark_lsn": state.get("cost_feed"),
                                    "history_rows": cost[0], "current": cost[1]}},
            "api_requests": api.requests,
            "repeat": {"changes_applied": inserted, "histories_identical": before == after},
            "database": mde.rel(W / "history.duckdb")}
    # END SOLUTION


# %%
try:
    log = run_log()
    (W / "run_log.json").write_text(json.dumps(log, indent=1, default=str), encoding="utf-8")
    print(json.dumps(log, indent=1, default=str))
    import re
    assert not re.search(r"[A-Za-z]:[\\/]|/home/|/Users/", json.dumps(log)), "a path of this computer is in the log"
except NotImplementedError:
    print("exercise not done yet")

# %% [markdown]
# ## 6 · What a monthly load cannot see
#
# The file behind the API keeps every version the procurement system ever had
# (`data/api/supplier_versions.json`; the API itself shows only the latest). Which versions up to
# 31 March never reached your history? Compare on the tracked fields.

# %%
# ✏️ Exercise: missed() -> sorted list of (supplier_code, updated_at) for versions not in supplier_history
def missed() -> list[tuple[str, str]]:
    # BEGIN SOLUTION
    versions = json.loads((mde.DATA / "api" / "supplier_versions.json").read_text(encoding="utf-8"))
    have = {(c, r, t, tier) for c, r, t, tier in con.sql(
        "SELECT supplier_code, region, payment_terms_days, tier FROM supplier_history").fetchall()}
    return sorted((v["supplier_code"], v["updated_at"]) for v in versions
                  if v["updated_at"] <= LOADS[-1]
                  and (v["supplier_code"], v["region"], v["payment_terms_days"], v["tier"]) not in have)
    # END SOLUTION


# %%
try:
    m = missed()
    print(m)
    mde.check("lab22_missed", m)
except NotImplementedError:
    print("exercise not done yet")

# %% [markdown]
# ✏️ *Why did the load miss it, and what would have caught it: a more frequent load, or a source
# that sends every change?*
#
# ## Check yourself
#
# 1. Why store the watermark after the merge and not before?
# <details><summary>Answer</summary>If the merge fails after the watermark moved, the next run starts past changes it
# never applied and they are lost. Stored after, a failure means the changes are fetched again and
# the hash comparison makes the second merge a no-op.</details>
#
# 2. The February feed holds one event twice. Which line of your code made that harmless?
# <details><summary>Answer</summary>`DISTINCT` over the event, and the `lsn` watermark: an event at or below the
# watermark is never applied again.</details>
#
# 3. A delete event closed a cost version and opened none. Why not delete the history rows?
# <details><summary>Answer</summary>Orders placed while the pair existed still need the cost valid on their date.
# History is closed, not erased (personal data is the exception, on Day 4).</details>
#
# **Carry forward:** the reference versions of these loads (`ref.py`) feed the dbt staging models
# on Day 3.

# %% [markdown]
# ## ✱ Stretch · The rate limit
#
# `api.set_now(..., throttle_once=True)` makes the next request answer `429 Too Many Requests`
# with a `Retry-After` header. Write `get_page_retry(url, log)` that waits and tries again, and
# records each wait in `log`.

# %%
# ✏️ Stretch: get_page_retry(url, waits) -> body; append (url path, seconds waited) to waits
def get_page_retry(url: str, waits: list) -> dict:
    # BEGIN SOLUTION
    import time, urllib.error
    for attempt in range(4):
        try:
            return get_page(url)
        except urllib.error.HTTPError as e:
            if e.code != 429 or attempt == 3:
                raise
            wait = float(e.headers.get("Retry-After", "1"))
            waits.append(("/suppliers", wait))
            time.sleep(wait)
    # END SOLUTION


# %%
waits = []
api.set_now(LOADS[-1], throttle_once=True)
try:
    body = get_page_retry(f"{api.base_url}/suppliers?limit=10", waits)
    print(len(body["data"]), "records after", waits)
except NotImplementedError:
    print("stretch not done")

# %%
api.close()
con.close()
