"""Helpers shared by the labs of DEV-DAT-201 Modern Data Engineering.

    import mde

- mde.ensure_data()        generate labs/data/ when it is missing (fixed seed, about a second)
- mde.work(name)           an empty work folder for one lab: labs/work/<name> (or $DD201_WORK/<name>)
- mde.pick(full, quick)    the small value when DD201_QUICK=1
- mde.check(key, value)    compare a result with the reference digest in checks.json; prints PASS
                           or "not yet". It never holds or prints the expected value.
- mde.SupplierAPI          the stand-in supplier API: a real HTTP server on 127.0.0.1, port chosen
                           by the system, stopped by "with" or .close()
- mde.dbt(project, *args)  run dbt-core in-process with target and log folders in the work folder
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import shutil
import threading
import time
from datetime import date, datetime
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

for _stream in (__import__("sys").stdout, __import__("sys").stderr):
    try:  # tables print box-drawing characters; a Windows console may default to another code page
        _stream.reconfigure(encoding="utf-8")
    except Exception:
        pass

import warnings

# deltalake announces a future change of its default reader on every read; the labs pin the version
warnings.filterwarnings("ignore", message="The pyarrow engine of to_pyarrow_table")

LABS = Path(__file__).resolve().parent
DATA = LABS / "data"
RAW = DATA / "raw"
CHECKS = LABS / "checks.json"
QUICK = os.environ.get("DD201_QUICK", "") == "1"
RECORD = os.environ.get("DD201_RECORD", "") == "1"  # maintainers only: write digests from a solution run
PSEUDO_KEY = os.environ.get("DD201_PSEUDO_KEY", "dd201-lab-only-pseudonym-key-not-secret")


def pick(full, quick):
    return quick if QUICK else full


def ensure_data(force: bool = False) -> Path:
    if force or not (DATA / "facts.json").exists():
        import prepare_data

        prepare_data.main()
    return DATA


def work(name: str, fresh: bool = True) -> Path:
    base = Path(os.environ.get("DD201_WORK", LABS / "work"))
    p = base / name
    if fresh and p.exists():
        shutil.rmtree(p)
    p.mkdir(parents=True, exist_ok=True)
    return p


def rel(p) -> str:
    """A path relative to labs/, for logs that must not carry a computer's folders."""
    p = Path(p).resolve()
    for base in (LABS, Path(os.environ.get("DD201_WORK", LABS / "work")).resolve().parent):
        try:
            return p.relative_to(base).as_posix()
        except ValueError:
            pass
    return p.name


# ------------------------------------------------------------------ checks
def _canon(v):
    if isinstance(v, Decimal):
        return format(v.normalize(), "f") if v == v.to_integral() else format(v, "f")
    if isinstance(v, float):
        return f"{v:.6f}"
    if isinstance(v, (datetime, date)):
        return v.isoformat()
    if isinstance(v, (list, tuple)):
        return [_canon(x) for x in v]
    if isinstance(v, dict):
        return {str(k): _canon(x) for k, x in sorted(v.items())}
    if v is None or isinstance(v, (bool, int, str)):
        return v
    if hasattr(v, "fetchall"):  # a DuckDB relation
        return _canon(v.fetchall())
    return str(v)


_LETTERS = str.maketrans("0123456789abcdef", "bcdfghjlmnpqrstv")


def digest(value) -> str:
    text = json.dumps(_canon(value), sort_keys=True, ensure_ascii=True, separators=(",", ":"))
    # each hex digit written as a consonant (no vowels, no k or x): no digest looks like a phone,
    # an ID or a card number, or spells a word. The prefix is public, not a secret: a check with a
    # small answer space can be found by trying every value, so checks.json holds lab answers only.
    return hashlib.sha256(("dd201|" + text).encode()).hexdigest()[:24].translate(_LETTERS)


def check(key: str, value) -> bool:
    """PASS when value matches the reference result for key. Prints no expected value."""
    d = digest(value)
    ref = json.loads(CHECKS.read_text(encoding="utf-8")) if CHECKS.exists() else {}
    if RECORD:
        ref[key] = d
        CHECKS.write_text(json.dumps(ref, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
        print(f"recorded {key}")
        return True
    ok = ref.get(key) == d
    print(f"PASS {key}" if ok else f"not yet: {key} differs from the reference result")
    return ok


def show(rel_or_df, n: int = 10):
    """Print a DuckDB relation or a list of rows without a notebook renderer."""
    if hasattr(rel_or_df, "show"):
        rel_or_df.show(max_rows=n)
    else:
        for row in list(rel_or_df)[:n]:
            print(row)


# ------------------------------------------------------------- DuckDB access
def connect(path=None):
    import duckdb

    con = duckdb.connect(str(path) if path else ":memory:")
    con.execute("SET threads TO 2")
    try:
        con.create_function("pseudonym", pseudonym, ["VARCHAR"], "VARCHAR")
    except Exception:  # already registered on this database
        pass
    return con


def raw_glob(name: str = "orders/extract_*.csv") -> str:
    return (RAW / name).as_posix()


# --------------------------------------------------------- the supplier API
class _Handler(BaseHTTPRequestHandler):
    api: "SupplierAPI"

    def log_message(self, *args):  # keep the notebook quiet
        pass

    def do_GET(self):
        api = self.server.api  # type: ignore[attr-defined]
        u = urlparse(self.path)
        if u.path != "/suppliers":
            return self._send(404, {"error": "not found"})
        api.requests += 1
        if api._throttle_next:
            api._throttle_next = False
            self.send_response(429)
            self.send_header("Retry-After", "1")
            self.end_headers()
            return
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        limit = min(int(q.get("limit", 10)), 25)
        since = q.get("updated_since", "")
        after = ("", "")
        if q.get("cursor"):
            after = tuple(json.loads(base64.urlsafe_b64decode(q["cursor"]).decode()))
        visible = [v for v in api.versions if v["updated_at"] <= api.now]
        latest = {}
        for v in visible:  # the API returns each supplier's current record, once
            latest[v["supplier_code"]] = v
        rows = sorted((v for v in latest.values() if v["updated_at"] > since),
                      key=lambda v: (v["updated_at"], v["supplier_code"]))
        rows = [v for v in rows if (v["updated_at"], v["supplier_code"]) > after]
        page = rows[:limit]
        nxt = None
        if len(rows) > limit:
            last = page[-1]
            nxt = base64.urlsafe_b64encode(json.dumps([last["updated_at"], last["supplier_code"]]).encode()).decode()
        self._send(200, {"data": page, "next_cursor": nxt})

    def _send(self, status, body):
        raw = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


class SupplierAPI:
    """The procurement system's supplier API, served locally. `now` is the simulated date-time up
    to which changes are visible; advance it between loads with set_now()."""

    def __init__(self, now: str = "2026-01-31T23:59:59"):
        ensure_data()
        self.versions = json.loads((DATA / "api" / "supplier_versions.json").read_text(encoding="utf-8"))
        self.now = now
        self.requests = 0
        self._throttle_next = False
        self._srv = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        self._srv.api = self  # type: ignore[attr-defined]
        self._t = threading.Thread(target=self._srv.serve_forever, daemon=True)
        self._t.start()
        self.base_url = f"http://127.0.0.1:{self._srv.server_address[1]}"

    def set_now(self, now: str, throttle_once: bool = False):
        self.now = now
        self._throttle_next = throttle_once

    def close(self):
        self._srv.shutdown()
        self._srv.server_close()
        self._t.join(timeout=5)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def http_get_json(url: str, retries: int = 3):
    """GET a JSON body; on 429 wait for Retry-After and try again."""
    import urllib.error
    import urllib.request

    for attempt in range(retries + 1):
        try:
            with urllib.request.urlopen(url, timeout=10) as r:
                return json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < retries:
                time.sleep(float(e.headers.get("Retry-After", "1")))
                continue
            raise


# ------------------------------------------------------------------- dbt
def dbt_project(dest: Path, remove: tuple[str, ...] = ()) -> Path:
    """Copy the course's dbt project (labs/mart) into dest/mart, leaving out the files in remove
    (paths relative to the project), for a lab that writes them."""
    src = LABS / "mart"
    p = Path(dest) / "mart"
    shutil.copytree(src, p, ignore=shutil.ignore_patterns("target", "logs", "*.duckdb"), dirs_exist_ok=True)
    for r in remove:
        (p / r).unlink()
    return p


def dbt(project: Path, *args: str, db=None, quiet: bool = True):
    """Run one dbt command in-process against the warehouse file db (default: warehouse.duckdb
    beside the project). Profiles, target and logs stay inside the project's folder."""
    os.environ.setdefault("DBT_SEND_ANONYMOUS_USAGE_STATS", "false")
    os.environ["DD201_DB"] = str(Path(db) if db else Path(project).parent / "warehouse.duckdb")
    from dbt.cli.main import dbtRunner

    project = Path(project)
    cmd = list(args) + ["--project-dir", str(project), "--profiles-dir", str(project),
                        "--target-path", str(project / "target"), "--log-path", str(project / "logs"),
                        "--log-level-file", "none"]
    if quiet:
        cmd = ["--quiet"] + cmd
    res = dbtRunner().invoke(cmd)
    return res


def dbt_results(res) -> list[tuple[str, str]]:
    """(node name, status) for every node of a dbt run, sorted."""
    out = []
    for r in getattr(res.result, "results", []) or []:
        out.append((r.node.name, str(r.status)))
    return sorted(out)


# ------------------------------------------------------------- pseudonyms
def pseudonym(code: str) -> str:
    """A keyed, repeatable pseudonym for a customer code (HMAC-SHA256, 16 hex characters)."""
    import hmac

    return "PK-" + hmac.new(PSEUDO_KEY.encode(), code.encode(), hashlib.sha256).hexdigest()[:16]


def one(con, query: str, params=None):
    """The first row of a query, or None. (DuckDB relations have no fetchone().)"""
    rows = con.sql(query, params=params).fetchall()
    return rows[0] if rows else None
