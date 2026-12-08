# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["duckdb>=2.0", "numpy>=2"]
# ///
# %% [markdown]
# # Lab 2.1 · A file load that a re-run cannot double
#
# Day 2 · Session 1 (Schema drift and idempotent loads) · 30 min · an addition to the entry's lab
# lines · AI-tutor: an assistant may explain, it does not write your code.
#
# A scheduler will run your load twice one day: after a timeout, a restart, a colleague's click.
# You load the weekly extracts into a landing table with a load log keyed by the file's content
# hash, so a second run adds nothing. Then the March files arrive with a column the table does
# not have, and the load must take it by name.
#
# **Tasks**
# - [ ] 1 · Load one extract and log it (6 min)
# - [ ] 2 · Skip files whose hash is already logged (8 min)
# - [ ] 3 · Re-run the whole load and compare counts (6 min)
# - [ ] 4 · Absorb the new column by name, not by position (7 min)
# - [ ] 5 · Explain why the re-sent copy passes the hash check, and what removes its lines (3 min)
# - [ ] ✱ Stretch · Load each file and its log row in one transaction, and show that a failure in the middle leaves neither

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

import hashlib
import mde

mde.ensure_data()
W = mde.work("lab21")
con = mde.connect(W / "landing.duckdb")
FILES = sorted((mde.RAW / "orders").glob("extract_*.csv"))
BEFORE_DRIFT = [f for f in FILES if f.name < "extract_2026-03"]
print(len(FILES), "extract files;", len(BEFORE_DRIFT), "before March")

# The landing table has the columns of the January files, all text, plus the source file.
first_cols = FILES[0].read_text(encoding="utf-8").splitlines()[0].split(",")
con.sql("CREATE TABLE landing (" + ", ".join(f"{c} VARCHAR" for c in first_cols) + ", source_file VARCHAR)")
con.sql("CREATE TABLE load_log (file_name VARCHAR, sha256 VARCHAR PRIMARY KEY, rows INTEGER, loaded_at TIMESTAMP)")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


# %% [markdown]
# ## 1 · Load one extract and log it
#
# Insert the file's rows into `landing` **by name** (`INSERT INTO landing BY NAME SELECT ...`),
# every column as text, with the file name in `source_file`. Then add one row to `load_log`: the
# file name, its SHA-256, the rows inserted and `now()`. Return the rows inserted.

# %%
# ✏️ Exercise: load_one(con, path) -> rows inserted
def load_one(con, path: Path) -> int:
    # BEGIN SOLUTION
    before = mde.one(con, "SELECT count(*) FROM landing")[0]
    con.sql(f"""INSERT INTO landing BY NAME
                SELECT *, '{path.name}' AS source_file
                FROM read_csv('{path.as_posix()}', all_varchar = true)""")
    n = mde.one(con, "SELECT count(*) FROM landing")[0] - before
    con.sql("INSERT INTO load_log VALUES (?, ?, ?, now())", params=[path.name, sha256(path), n])
    return n
    # END SOLUTION


# %%
try:
    n = load_one(con, FILES[0])
    print(FILES[0].name, "->", n, "rows")
    con.sql("SELECT file_name, rows FROM load_log").show()
except NotImplementedError:
    print("exercise not done yet")

# %% [markdown]
# ## 2 · Skip what is already loaded
#
# A file whose content hash is in the log has been loaded, whatever its name. Return 0 for it
# without touching `landing`; otherwise load it with `load_one`.

# %%
# ✏️ Exercise: load_new(con, path) -> rows inserted (0 when the hash is already logged)
def load_new(con, path: Path) -> int:
    # BEGIN SOLUTION
    if mde.one(con, "SELECT count(*) FROM load_log WHERE sha256 = ?", [sha256(path)])[0]:
        return 0
    return load_one(con, path)
    # END SOLUTION


# %% [markdown]
# ## 3 · Run it twice
#
# Load every file before March, then run exactly the same load again.

# %%
def load_all(files):
    return sum(load_new(con, f) for f in files)


try:
    first = load_all(BEFORE_DRIFT)
    rows_1 = mde.one(con, "SELECT count(*) FROM landing")[0]
    second = load_all(BEFORE_DRIFT)
    rows_2 = mde.one(con, "SELECT count(*) FROM landing")[0]
    print(f"first run inserted {first}, second run inserted {second}; landing {rows_1} -> {rows_2}")
    mde.check("lab21_rerun", [first, second, rows_1, rows_2])
except NotImplementedError:
    print("exercise not done yet")

# %% [markdown]
# ## 4 · A column arrives
#
# From March the extracts carry a `channel` column. Try loading a March file first and read the
# error. Then write `add_missing_columns`: compare the file's header with the table's columns and
# add each new one as `VARCHAR`. Earlier rows get NULL in it, which is true: they were never told.

# %%
march = [f for f in FILES if f not in BEFORE_DRIFT]
try:
    load_new(con, march[0])
except NotImplementedError:
    print("exercise not done yet")
except Exception as e:  # expected: the table has no column channel
    print(type(e).__name__, "-", str(e).splitlines()[0][:120])


# %%
# ✏️ Exercise: add_missing_columns(con, path) -> list of the columns added to landing
def add_missing_columns(con, path: Path) -> list[str]:
    # BEGIN SOLUTION
    header = path.read_text(encoding="utf-8").splitlines()[0].split(",")
    have = {r[0] for r in con.sql("SELECT column_name FROM information_schema.columns WHERE table_name = 'landing'").fetchall()}
    added = [c for c in header if c not in have]
    for c in added:
        con.sql(f"ALTER TABLE landing ADD COLUMN {c} VARCHAR")
    return added
    # END SOLUTION


# %%
try:
    added = []
    for f in march:
        added += add_missing_columns(con, f)
        load_new(con, f)
    load_all(FILES)  # once more over everything: nothing new
    summary = con.sql("""SELECT count(DISTINCT source_file) AS files, count(*) AS rows,
                                count(*) FILTER (WHERE channel IS NULL) AS rows_without_channel
                         FROM landing""").fetchall()[0]
    print("columns added:", added, "| files, rows, rows without channel:", summary)
    mde.check("lab21_drift", [added, *summary])
except NotImplementedError:
    print("exercise not done yet")

# %% [markdown]
# ## 5 · The re-sent copy
#
# Look at the two files from 12 February.

# %%
con.sql("""SELECT l.file_name, l.rows, left(l.sha256, 12) AS sha256_start
           FROM load_log l WHERE file_name LIKE 'extract_2026-02-12%' ORDER BY file_name""").show()

# %% [markdown]
# ✏️ *In two sentences: why did the hash check let the second file in, and which step of the
# pipeline removes its lines from the figures?*
#
# ## Check yourself
#
# 1. Why key the log on the content hash and not on the file name?
# <details><summary>Answer</summary>A file can be re-delivered under a new name, or a name can be reused for different
# content. The hash identifies the content itself.</details>
#
# 2. Why insert by name and not by position?
# <details><summary>Answer</summary>A source that adds, removes or reorders columns would shift values into the wrong
# columns by position. By name, an added column is either taken or refused, never misplaced.</details>
#
# 3. The load inserted the rows and then failed before writing the log row. What happens on the
# next run?
# <details><summary>Answer</summary>The file is not in the log, so it is loaded again and its rows are doubled. The data
# and the log row must be written in one transaction: that is the stretch.</details>
#
# **Carry forward:** Lab 2.2 applies the same "at most once" idea to an API and a change feed.

# %% [markdown]
# ## ✱ Stretch · One transaction
#
# Wrap the insert and the log row in `BEGIN` ... `COMMIT`, raise an error between them, and show
# that after `ROLLBACK` neither the rows nor the log row are there.

# %%
# ✏️ Stretch: load_atomic(con, path, fail_between=False)
def load_atomic(con, path: Path, fail_between: bool = False) -> int:
    # BEGIN SOLUTION
    con.sql("BEGIN TRANSACTION")
    try:
        con.sql(f"INSERT INTO landing BY NAME SELECT *, '{path.name}' AS source_file FROM read_csv('{path.as_posix()}', all_varchar = true)")
        if fail_between:
            raise RuntimeError("simulated failure between the data and the log row")
        con.sql("INSERT INTO load_log VALUES (?, ?, (SELECT count(*) FROM landing WHERE source_file = ?), now())",
                params=[path.name, sha256(path) + "-copy", path.name])
        con.sql("COMMIT")
    except Exception:
        con.sql("ROLLBACK")
        raise
    return 1
    # END SOLUTION


# %%
before = mde.one(con, "SELECT count(*) FROM landing")[0], mde.one(con, "SELECT count(*) FROM load_log")[0]
try:
    load_atomic(con, FILES[0], fail_between=True)
except NotImplementedError:
    print("stretch not done")
except RuntimeError as e:
    print("failed as planned:", e)
after = mde.one(con, "SELECT count(*) FROM landing")[0], mde.one(con, "SELECT count(*) FROM load_log")[0]
print("landing rows and log rows, before and after the failed load:", before, after)

# %%
con.close()
