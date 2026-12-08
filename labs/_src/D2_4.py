# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["duckdb>=2.0", "numpy>=2"]
# ///
# %% [markdown]
# # Lab 2.4 · Classify every field, keep only what the report needs
#
# Day 2 · Session 4 (Classifying fields and dropping what is not needed) · 30 min · an addition to
# the entry's lab lines · AI-tutor: an assistant may explain, it does not write your code.
#
# About a third of the trading company's customers are sole traders: their customer record is
# a person's record. The margin report needs a customer's type, segment, region and district by
# month, nothing else. You build the classification register of every source field, replace the
# customer code with a keyed pseudonym, serve customers without contact fields, and write the test
# that fails if a contact field ever reaches the served layer.
#
# The four levels used here are **this course's own scheme for a private company, modelled on**
# the four levels of the national Data Classification Policy (Top Secret, Secret, Restricted,
# Public), which applies to public entities. The personal-data flag follows the PDPL's idea of
# personal data and of keeping only the minimum necessary.
#
# **Tasks**
# - [ ] 1 · List every source field with the system it comes from (5 min)
# - [ ] 2 · Classify each field and mark whether the margin report needs it (8 min)
# - [ ] 3 · Pseudonymise the customer code with a keyed hash (6 min)
# - [ ] 4 · Build the served customer table without contact fields (6 min)
# - [ ] 5 · Test the served layer for contact data (5 min)
# - [ ] ✱ Stretch · Show why an unkeyed hash of the customer code protects nothing: reverse it for all 400 codes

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

import csv, hashlib, hmac, json
import mde

mde.ensure_data()
W = mde.work("lab24")
con = mde.connect(W / "lab24.duckdb")
con.sql("CREATE SCHEMA served")
api_record = json.loads((mde.DATA / "api" / "supplier_versions.json").read_text(encoding="utf-8"))[-1]
print("one supplier record as the API sends it:", sorted(api_record))

# %% [markdown]
# ## 1 · Every field, with its system
#
# Three systems feed the pipeline: the sales system (`orders/extract_*.csv`, take the widest
# header), the customer file (`customers.csv`) and the supplier API (the keys of one record).
# Return `(system, field)` pairs, sorted.

# %%
# ✏️ Exercise: source_fields() -> sorted [(system, field)] with system in {"sales", "customers", "supplier_api"}
def source_fields() -> list[tuple[str, str]]:
    # BEGIN SOLUTION
    header = lambda p: p.read_text(encoding="utf-8").splitlines()[0].split(",")
    sales = set()
    for f in (mde.RAW / "orders").glob("extract_*.csv"):
        sales |= set(header(f))
    return sorted([("sales", c) for c in sales] + [("customers", c) for c in header(mde.RAW / "customers.csv")]
                  + [("supplier_api", c) for c in api_record])
    # END SOLUTION


# %%
try:
    FIELDS = source_fields()
    print(len(FIELDS), "fields")
    mde.check("lab24_fields", FIELDS)
except NotImplementedError:
    print("exercise not done yet")
    FIELDS = []

# %% [markdown]
# ## 2 · The register
#
# For each field decide:
# - `level`: Public, Restricted, Secret or Top Secret, by the harm its disclosure would do;
# - `personal`: true when it identifies a person or relates to an identifiable person (a sole
#   trader's customer code and contact details do);
# - `action`: `keep` (the margin report needs it), `pseudonymise` (needed only as a join key) or
#   `drop` (not needed by the report);
# - `reason`: one line.
#
# The margin report needs: every sales field, the customer's type, segment, region and district,
# and the supplier's region, payment terms and tier with the time they changed.

# %%
# ✏️ Exercise: register(fields) -> {(system, field): (level, personal, action, reason)}
def register(fields) -> dict:
    REGISTER = {}
    # BEGIN SOLUTION
    for system, field in fields:
        REGISTER[(system, field)] = ("Restricted", False, "keep", "needed by the margin report")
    REGISTER[("sales", "customer_code")] = ("Restricted", True, "pseudonymise", "join key only; identifies a sole trader")
    REGISTER[("customers", "customer_code")] = ("Restricted", True, "pseudonymise", "join key only; identifies a sole trader")
    for f in ["contact_role", "contact_phone", "contact_email", "registration_ref"]:
        REGISTER[("customers", f)] = ("Secret", True, "drop", "contact or registration detail; not needed by the report")
    REGISTER[("customers", "credit_limit")] = ("Secret", True, "drop", "a sole trader's financial detail; not needed")
    REGISTER[("customers", "created_on")] = ("Restricted", True, "drop", "not needed: first orders come from the sales lines")
    for f in ["contact_email", "contact_phone"]:
        REGISTER[("supplier_api", f)] = ("Secret", True, "drop", "a person's business contact; not needed by the report")
    REGISTER[("supplier_api", "label")] = ("Restricted", False, "drop", "display text; the code identifies the supplier")
    REGISTER[("supplier_api", "currency_code")] = ("Restricted", False, "drop", "added by the API in March; no report uses it yet")
    # END SOLUTION
    return REGISTER


# %%
try:
    REGISTER = register(FIELDS)
except NotImplementedError:
    REGISTER = {}
if REGISTER:
    missing = [f for f in FIELDS if f not in REGISTER]
    assert not missing, f"fields without a decision: {missing}"
    with (W / "register.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["system", "field", "level", "personal", "action", "reason"])
        for k in sorted(REGISTER):
            w.writerow([*k, *REGISTER[k]])
    customers_actions = sorted((f, REGISTER[(s, f)][2]) for s, f in REGISTER if s == "customers")
    print(customers_actions)
    mde.check("lab24_customer_actions", customers_actions)
else:
    print("exercise not done yet")


# %% [markdown]
# ## 3 · A keyed pseudonym
#
# `PK-` followed by the first 16 hex characters of HMAC-SHA256 of the customer code, with the key
# in `mde.PSEUDO_KEY`. In production the key lives in a secrets store, never in the repository;
# this lab key is public and protects nothing outside the lab.

# %%
# ✏️ Exercise: pseudo(code) -> "PK-" + 16 hex characters
def pseudo(code: str) -> str:
    # BEGIN SOLUTION
    return "PK-" + hmac.new(mde.PSEUDO_KEY.encode(), code.encode(), hashlib.sha256).hexdigest()[:16]
    # END SOLUTION


# %%
try:
    same = all(pseudo(c) == mde.pseudonym(c) for c in ["CU-00001", "CU-00137", "CU-00400"])
    print("matches the pipeline's pseudonym:", same)
    mde.check("lab24_pseudonym", same)
except NotImplementedError:
    print("exercise not done yet")

# %% [markdown]
# ## 4 · The served customer table
#
# Create `served.customers` from `customers.csv` with the columns the register keeps, and the
# pseudonym as `customer_key` in place of the code. Nothing the register drops may appear.

# %%
# ✏️ Exercise: serve_customers(con) creates served.customers
def serve_customers(con):
    # BEGIN SOLUTION
    con.sql(f"""
        CREATE OR REPLACE TABLE served.customers AS
        SELECT pseudonym(customer_code) AS customer_key, customer_type, segment, region, district
        FROM read_csv('{mde.raw_glob("customers.csv")}', all_varchar = true)
        ORDER BY customer_key""")
    # END SOLUTION


# %%
try:
    serve_customers(con)
    con.sql("SELECT * FROM served.customers LIMIT 3").show()
    print(con.sql("SELECT count(*), count(DISTINCT customer_key) FROM served.customers").fetchall())
except NotImplementedError:
    print("exercise not done yet")

# %% [markdown]
# ## 5 · The test
#
# Write a test over **every** table in the `served` schema: no column whose name suggests contact
# data (`contact`, `phone`, `email`, `registration`), and no text value that looks like one (an
# `@`, a `PH-` code, a `CR-X-` reference, or a raw customer code `CU-`). Return the offending
# `(table, column)` pairs. Then prove the test can fail: a colleague's served table with an email in
# it must be caught.

# %%
# ✏️ Exercise: contact_leaks(con) -> sorted [(table, column)] that leak contact data or raw codes
def contact_leaks(con) -> list[tuple[str, str]]:
    # BEGIN SOLUTION
    cols = con.sql("""SELECT table_name, column_name, data_type FROM information_schema.columns
                      WHERE table_schema = 'served' ORDER BY ALL""").fetchall()
    bad = set()
    for t, c, typ in cols:
        if any(w in c.lower() for w in ["contact", "phone", "email", "registration"]):
            bad.add((t, c))
        elif typ == "VARCHAR" and mde.one(con, f"""SELECT count(*) FROM served."{t}"
                WHERE regexp_matches("{c}", '@|PH-|CR-X-|CU-[0-9]')""")[0]:
            bad.add((t, c))
    return sorted(bad)
    # END SOLUTION


# %%
try:
    print("served layer leaks:", contact_leaks(con))
    con.sql(f"""CREATE TABLE served.orders_by_customer AS
                SELECT pseudonym(customer_code) AS customer_key, contact_email AS notify
                FROM read_csv('{mde.raw_glob("customers.csv")}', all_varchar = true)""")
    caught = contact_leaks(con)
    print("after a colleague's table:", caught)
    mde.check("lab24_leak_test", caught)
    con.sql("DROP TABLE served.orders_by_customer")
    assert contact_leaks(con) == []
except NotImplementedError:
    print("exercise not done yet")

# %% [markdown]
# ## Check yourself
#
# 1. Why a keyed hash and not a plain SHA-256 of the code?
# <details><summary>Answer</summary>The codes follow a pattern and there are few of them: anyone can hash every
# possible code and look the result up. Without the key that cannot be done. The stretch shows it.</details>
#
# 2. Is a pseudonymised customer table still personal data?
# <details><summary>Answer</summary>Yes, for whoever holds the key or can link it back: pseudonymisation reduces the
# risk, it does not make the data anonymous. It still needs a classification and an owner.</details>
#
# 3. The test passed today. What makes it keep passing?
# <details><summary>Answer</summary>Running it in every build, over every served table, so a new table is tested
# without anyone remembering to add it. On Day 3 it becomes part of the contract.</details>
#
# **Carry forward:** the reference pipeline serves `customer_history` the same way: pseudonym in,
# contact fields out.

# %% [markdown]
# ## ✱ Stretch · An unkeyed hash protects nothing
#
# Suppose the table held `sha256(customer_code)` instead. Build the lookup from every possible
# code (`CU-00001` to `CU-99999`) and reverse the 400 hashes.

# %%
# ✏️ Stretch: reverse(hashes) -> {hash: code}
def reverse(hashes: set[str]) -> dict[str, str]:
    # BEGIN SOLUTION
    out = {}
    for i in range(1, 100000):
        code = f"CU-{i:05d}"
        h = hashlib.sha256(code.encode()).hexdigest()
        if h in hashes:
            out[h] = code
    return out
    # END SOLUTION


# %%
codes = [r[0] for r in con.sql(f"SELECT customer_code FROM read_csv('{mde.raw_glob('customers.csv')}', all_varchar = true)").fetchall()]
try:
    found = reverse({hashlib.sha256(c.encode()).hexdigest() for c in codes})
    print(f"reversed {len(found)} of {len(codes)} unkeyed hashes")
except NotImplementedError:
    print("stretch not done")

# %%
con.close()
