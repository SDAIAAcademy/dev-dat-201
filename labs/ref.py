"""The reference pipeline: the supplied starting state of every lab.

Each function builds one layer the way the course's reference solution does, so a lab can start
from it without the result of another lab. The lab solutions in labs/solutions/ build the same
layers step by step; this module is what the safety nets and the later days load.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

import mde

SUPPLIER_LOADS = ["2026-01-31T23:59:59", "2026-02-28T23:59:59", "2026-03-31T23:59:59"]


# ---------------------------------------------------------------- Day 1
def raw_order_lines(con):
    """raw_order_lines: every extract row as text, with its file name (union by column name)."""
    mde.ensure_data()
    con.sql(f"""
        CREATE OR REPLACE TABLE raw_order_lines AS
        SELECT * REPLACE (regexp_extract(filename, '[^/\\\\]+$') AS filename)
        FROM read_csv('{mde.raw_glob()}', all_varchar = true, union_by_name = true, filename = true)
    """)


def clean_order_lines(con):
    """clean_order_lines (typed, every version) and quarantine (rows that fail the types or rules)."""
    raw_order_lines(con)
    con.sql("""
        CREATE OR REPLACE TABLE typed AS
        SELECT filename, extract_id, TRY_CAST(extracted_at AS TIMESTAMP) AS extracted_at,
               order_id, TRY_CAST(line_no AS INTEGER) AS line_no,
               TRY_CAST(order_date AS DATE) AS order_date, branch_code, customer_code, item_code,
               TRY_CAST(qty AS INTEGER) AS qty, TRY_CAST(unit_price AS DECIMAL(12, 2)) AS unit_price,
               TRY_CAST(discount_pct AS INTEGER) AS discount_pct, status,
               TRY_CAST(updated_at AS TIMESTAMP) AS updated_at, channel
        FROM raw_order_lines;
        CREATE OR REPLACE TABLE quarantine AS
        SELECT *, CASE WHEN order_date IS NULL THEN 'order_date not a date'
                       WHEN qty IS NULL OR qty <= 0 THEN 'qty not a positive integer'
                       ELSE 'other' END AS reason
        FROM typed WHERE order_date IS NULL OR qty IS NULL OR qty <= 0 OR unit_price IS NULL;
        CREATE OR REPLACE TABLE clean_order_lines AS
        SELECT * FROM typed WHERE NOT (order_date IS NULL OR qty IS NULL OR qty <= 0 OR unit_price IS NULL);
        DROP TABLE typed;
    """)


def latest_order_lines(con):
    """order_lines: the latest version of each order line; re-sent copies and older statuses dropped."""
    clean_order_lines(con)
    con.sql("""
        CREATE OR REPLACE TABLE order_lines AS
        SELECT * EXCLUDE (rn) FROM (
            SELECT *, row_number() OVER (PARTITION BY order_id, line_no
                                         ORDER BY updated_at DESC, extracted_at DESC) AS rn
            FROM clean_order_lines) WHERE rn = 1
    """)


# ---------------------------------------------------------------- Day 2
def load_supplier_history(con, api=None, loads=SUPPLIER_LOADS):
    """supplier_history (type 2) from the supplier API, loaded once per month-end."""
    con.sql("""
        CREATE TABLE IF NOT EXISTS supplier_history (supplier_code VARCHAR, region VARCHAR,
            payment_terms_days INTEGER, tier VARCHAR, row_hash VARCHAR, valid_from TIMESTAMP,
            valid_to TIMESTAMP, is_current BOOLEAN);
        CREATE TABLE IF NOT EXISTS load_state (source VARCHAR PRIMARY KEY, watermark VARCHAR);
    """)
    own = api is None
    api = api or mde.SupplierAPI()
    try:
        for now in loads:
            api.set_now(now)
            supplier_increment(con, api)
    finally:
        if own:
            api.close()


def fetch_suppliers(api, since: str) -> list[dict]:
    rows, cursor = [], None
    while True:
        url = f"{api.base_url}/suppliers?limit=10&updated_since={since}"
        if cursor:
            url += f"&cursor={cursor}"
        body = mde.http_get_json(url)
        rows += body["data"]
        cursor = body["next_cursor"]
        if not cursor:
            return rows


def supplier_increment(con, api) -> int:
    """One incremental load: fetch what changed since the stored watermark, merge as type 2."""
    wm = mde.one(con, "SELECT watermark FROM load_state WHERE source = 'supplier_api'")
    since = wm[0] if wm else ""
    rows = fetch_suppliers(api, since)
    if not rows:
        return 0
    con.sql("CREATE OR REPLACE TEMP TABLE incoming (supplier_code VARCHAR, region VARCHAR, payment_terms_days INTEGER, tier VARCHAR, updated_at TIMESTAMP)")
    con.executemany("INSERT INTO incoming VALUES (?, ?, ?, ?, ?)",
                    [(r["supplier_code"], r["region"], r["payment_terms_days"], r["tier"], r["updated_at"]) for r in rows])
    con.sql("""
        CREATE OR REPLACE TEMP TABLE changed AS
        SELECT i.*, md5(concat_ws('|', i.region, i.payment_terms_days, i.tier)) AS row_hash,
               h.supplier_code IS NULL AS first_seen
        FROM incoming i LEFT JOIN supplier_history h
          ON h.supplier_code = i.supplier_code AND h.is_current
        WHERE h.row_hash IS DISTINCT FROM md5(concat_ws('|', i.region, i.payment_terms_days, i.tier));
        UPDATE supplier_history h SET valid_to = c.updated_at, is_current = false
        FROM changed c WHERE h.supplier_code = c.supplier_code AND h.is_current;
        INSERT INTO supplier_history
        SELECT supplier_code, region, payment_terms_days, tier, row_hash,
               -- the first version ever seen is assumed valid from the start: the API keeps no history
               CASE WHEN first_seen THEN TIMESTAMP '2000-01-01' ELSE updated_at END, NULL, true
        FROM changed;
    """)
    new_wm = max(r["updated_at"] for r in rows)
    con.sql("INSERT OR REPLACE INTO load_state VALUES ('supplier_api', ?)", params=[new_wm])
    return mde.one(con, "SELECT count(*) FROM changed")[0]


def load_cost_history(con, files=None):
    """cost_history (type 2) from the change feed files, applied in log order, at most once."""
    con.sql("""
        CREATE TABLE IF NOT EXISTS cost_history (supplier_code VARCHAR, item_code VARCHAR,
            unit_cost DECIMAL(12, 2), valid_from TIMESTAMP, valid_to TIMESTAMP, is_current BOOLEAN);
        CREATE TABLE IF NOT EXISTS load_state (source VARCHAR PRIMARY KEY, watermark VARCHAR);
    """)
    files = files or sorted((mde.RAW / "cost_feed").glob("cost_feed_*.jsonl"))
    for f in files:
        apply_cost_file(con, f)


def apply_cost_file(con, path) -> int:
    wm = mde.one(con, "SELECT watermark FROM load_state WHERE source = 'cost_feed'")
    last = int(wm[0]) if wm else -1
    con.sql(f"""
        CREATE OR REPLACE TEMP TABLE ev AS
        SELECT DISTINCT lsn, op, CAST(committed_at AS TIMESTAMP) AS committed_at,
               key.supplier_code AS supplier_code, key.item_code AS item_code,
               CAST(after.unit_cost AS DECIMAL(12, 2)) AS unit_cost
        FROM read_json('{Path(path).as_posix()}', format = 'newline_delimited')
        WHERE lsn > {last};
        CREATE OR REPLACE TEMP TABLE versions AS
        SELECT supplier_code, item_code, unit_cost, committed_at AS valid_from,
               lead(committed_at) OVER (PARTITION BY supplier_code, item_code ORDER BY lsn) AS valid_to, op
        FROM ev;
        UPDATE cost_history h SET valid_to = f.first_at, is_current = false
        FROM (SELECT supplier_code, item_code, min(committed_at) AS first_at FROM ev GROUP BY ALL) f
        WHERE h.supplier_code = f.supplier_code AND h.item_code = f.item_code AND h.is_current;
        INSERT INTO cost_history
        SELECT supplier_code, item_code, unit_cost, valid_from, valid_to, valid_to IS NULL
        FROM versions WHERE op <> 'd';
    """)
    n = mde.one(con, "SELECT count(*) FROM ev")[0]
    if n:
        con.sql("INSERT OR REPLACE INTO load_state SELECT 'cost_feed', CAST(max(lsn) AS VARCHAR) FROM ev")
    return n


def customer_history(con):
    """customer_history (type 2, pseudonymised): contact fields and registration reference dropped."""
    mde.ensure_data()
    with (mde.RAW / "customers.csv").open(encoding="utf-8") as f:
        base = {r["customer_code"]: r for r in csv.DictReader(f)}
    with (mde.RAW / "customer_changes.csv").open(encoding="utf-8") as f:
        changes = sorted(csv.DictReader(f), key=lambda r: (r["customer_code"], r["changed_on"]))
    keep = ["customer_type", "segment", "region", "district"]
    rows = []
    by = {}
    for ch in changes:
        by.setdefault(ch["customer_code"], []).append(ch)
    for code, rec in sorted(base.items()):
        state = {k: rec[k] for k in keep}
        start = "2026-01-01"
        for ch in by.get(code, []):
            if ch["field"] not in keep:  # a contact change is not a change of the kept record
                continue
            rows.append((mde.pseudonym(code), *state.values(), start, ch["changed_on"], False))
            state = dict(state, **{ch["field"]: ch["new_value"]})
            start = ch["changed_on"]
        rows.append((mde.pseudonym(code), *state.values(), start, None, True))
    con.sql("""CREATE OR REPLACE TABLE customer_history (customer_key VARCHAR, customer_type VARCHAR,
        segment VARCHAR, region VARCHAR, district VARCHAR, valid_from DATE, valid_to DATE, is_current BOOLEAN)""")
    con.executemany("INSERT INTO customer_history VALUES (?, ?, ?, ?, ?, ?, ?, ?)", rows)


def masters(con):
    mde.ensure_data()
    con.sql(f"""
        CREATE OR REPLACE TABLE items AS SELECT item_code, category, unit, CAST(list_price AS DECIMAL(12,2)) AS list_price,
               primary_supplier FROM read_csv('{mde.raw_glob("items.csv")}', all_varchar = true);
        CREATE OR REPLACE TABLE branches AS SELECT * FROM read_csv('{mde.raw_glob("branches.csv")}', all_varchar = true);
    """)


def build_sources(db_path) -> Path:
    """The warehouse file the dbt project reads: schema src with every staged source."""
    db_path = Path(db_path)
    con = mde.connect(db_path)
    try:
        # replaced as a whole on every run, so a re-run never adds to what is there
        con.sql("DROP SCHEMA IF EXISTS src CASCADE; CREATE SCHEMA src; USE src;")
        clean_order_lines(con)
        con.sql("DROP TABLE raw_order_lines")
        masters(con)
        load_supplier_history(con)
        load_cost_history(con)
        customer_history(con)
        con.sql("""CREATE OR REPLACE TABLE order_lines_versions AS
                       SELECT * EXCLUDE (customer_code), pseudonym(customer_code) AS customer_key FROM clean_order_lines""")
        con.sql("DROP TABLE clean_order_lines")
    finally:
        con.close()
    return db_path

