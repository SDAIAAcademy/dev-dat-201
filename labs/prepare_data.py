# /// script
# requires-python = ">=3.11"
# ///
"""Generate the trading company's synthetic sources into labs/data/ (fixed seed, same bytes on
every run, Python standard library only).

    uv run prepare_data.py            # from labs/

The trading company is fictional: a wholesale distributor of commercial kitchen and catering
supplies in one unnamed region. Every code is invented (items IT-0001, suppliers SUP-001,
customers CU-00001, branches BR-1 to BR-3). Contact fields are format-invalid on purpose: phones
are PH- codes, e-mail addresses end in example.invalid. No person names exist anywhere.

What it writes:
  data/raw/orders/extract_<date>.csv   weekly sales extracts (14), plus one re-sent copy
  data/raw/customers.csv, items.csv, branches.csv, supplier_items_initial.csv
  data/raw/cost_feed/cost_feed_<month>.jsonl   change feed of supplier item costs
  data/api/supplier_versions.json      what the supplier API serves (read by mde.SupplierAPI)
  data/legacy_margin_report.csv        the monthly report nobody trusts
"""
from __future__ import annotations

import csv
import json
import random
from datetime import date, datetime, timedelta
from pathlib import Path

SEED = 201
LABS = Path(__file__).resolve().parent
OUT = LABS / "data"
START = date(2026, 1, 1)
END = date(2026, 3, 31)
EXTRACT_DAYS = [START + timedelta(days=7 * k) for k in range(1, 15)]  # 2026-01-08 .. 2026-04-09
RESENT = date(2026, 2, 12)
DRIFT_FROM = date(2026, 3, 1)  # extracts from here add the column "channel"
BAD_EXTRACT = date(2026, 2, 19)
ERASE = "CU-00137"
REGIONS = ["RG-A", "RG-B", "RG-C", "RG-D", "RG-E"]
BRANCHES = [("BR-1", "RG-A"), ("BR-2", "RG-C"), ("BR-3", "RG-E")]
CATEGORIES = ["cookware", "cutlery", "small appliances", "disposables", "cleaning", "textiles", "storage"]
SEGMENTS = ["restaurant", "cafe", "hotel kitchen", "shop", "caterer"]


def money(minor: int) -> str:
    return f"{minor // 100}.{minor % 100:02d}"


def ts(d: date, minutes: int) -> str:
    """An ISO timestamp, minutes after midnight of d."""
    return (datetime(d.year, d.month, d.day) + timedelta(minutes=minutes)).isoformat()


def write_csv(path: Path, header: list[str], rows: list[list]):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def main() -> None:
    rng = random.Random(SEED)

    # ---------------------------------------------------------------- masters
    suppliers = [f"SUP-{i:03d}" for i in range(1, 31)]
    items = []
    for i in range(1, 151):
        code = f"IT-{i:04d}"
        cat = CATEGORIES[(i * 7) % len(CATEGORIES)]
        price = rng.randrange(800, 180000)  # minor units
        primary = suppliers[rng.randrange(len(suppliers))]
        unit = rng.choice(["each", "box", "carton"])
        items.append({"item_code": code, "category": cat, "unit": unit, "list_price": price, "primary": primary})
    dual = set(rng.sample([it["item_code"] for it in items], 14))  # items with a second supplier

    customers = []
    for i in range(1, 401):
        code = f"CU-{i:05d}"
        sole = rng.random() < 0.3 or code == ERASE
        customers.append({
            "customer_code": code,
            "customer_type": "sole trader" if sole else "company",
            "segment": rng.choice(SEGMENTS),
            "region": rng.choice(REGIONS),
            "district": f"D-{rng.randrange(1, 41):02d}",
            "contact_role": rng.choice(["owner", "manager", "buyer"]),
            "contact_phone": f"PH-C{i:05d}-{rng.randrange(10, 99)}",
            "contact_email": f"cu-{i:05d}@example.invalid",
            "registration_ref": f"CR-X-{i:05d}",
            "credit_limit": money(rng.choice([500000, 1000000, 2500000, 5000000])),
            "created_on": (date(2023, 1, 1) + timedelta(days=rng.randrange(0, 1000))).isoformat(),
        })
    weights = [rng.paretovariate(1.4) for _ in customers]

    write_csv(OUT / "raw" / "items.csv", ["item_code", "category", "unit", "list_price", "primary_supplier"],
              [[it["item_code"], it["category"], it["unit"], money(it["list_price"]), it["primary"]] for it in items])
    write_csv(OUT / "raw" / "customers.csv", list(customers[0].keys()), [list(c.values()) for c in customers])
    write_csv(OUT / "raw" / "branches.csv", ["branch_code", "region"], [list(b) for b in BRANCHES])
    # changes to customer records in the quarter (segment, district or contact), one row per change
    changes = []
    for c in rng.sample(customers, 30) + [customers[int(ERASE[3:]) - 1]]:
        d = START + timedelta(days=rng.randrange(10, 85))
        field = rng.choice(["segment", "district", "contact_phone"])
        if c["customer_code"] == ERASE:
            field = "district"
        if field == "segment":
            new = SEGMENTS[(SEGMENTS.index(c["segment"]) + 1) % len(SEGMENTS)]
        elif field == "district":
            new = f"D-{(int(c['district'][2:]) % 40) + 1:02d}"
        else:
            new = c["contact_phone"][:-2] + f"{rng.randrange(10, 99)}"
        changes.append([c["customer_code"], d.isoformat(), field, new])
    changes.sort()
    write_csv(OUT / "raw" / "customer_changes.csv", ["customer_code", "changed_on", "field", "new_value"], changes)

    # ------------------------------------------------- supplier item costs (CDC)
    # cost history: (supplier, item) -> list of (valid_from, cost_minor or None for deleted)
    pairs = [(it["primary"], it["item_code"]) for it in items]
    for it in items:
        if it["item_code"] in dual:
            other = suppliers[(suppliers.index(it["primary"]) + 7) % len(suppliers)]
            pairs.append((other, it["item_code"]))
    price_of = {it["item_code"]: it["list_price"] for it in items}
    prim_of = {it["item_code"]: it["primary"] for it in items}
    history: dict[tuple[str, str], list[tuple[date, int | None]]] = {}
    for p in pairs:
        history[p] = [(START, int(price_of[p[1]] * rng.uniform(0.55, 0.78)))]
    events = []  # (commit date, minute, op, key, cost)
    lsn = 5000
    for p in sorted(pairs):
        events.append((date(2025, 12, 31), 0, "r", p, history[p][0][1]))
    changed = rng.sample(sorted(pairs), 40)
    for p in changed:
        d = START + timedelta(days=rng.randrange(5, 85))
        new = int(history[p][-1][1] * rng.choice([1.04, 1.06, 1.08, 0.95]))
        history[p].append((d, new))
        events.append((d, rng.randrange(60, 1300), "u", p, new))
    # one pair stops (delete), one new pair starts (insert)
    first_dual = sorted(dual)[0]
    gone = next(p for p in pairs if p[1] == first_dual and p[0] != prim_of[first_dual])
    d_gone = date(2026, 2, 20)
    history[gone] = [h for h in history[gone] if h[0] < d_gone]
    events = [e for e in events if not (e[3] == gone and e[0] >= d_gone)]
    history[gone].append((d_gone, None))
    events.append((d_gone, 600, "d", gone, None))
    newp = (suppliers[3], items[5]["item_code"]) if (suppliers[3], items[5]["item_code"]) not in history else (suppliers[4], items[5]["item_code"])
    d_new = date(2026, 3, 10)
    history[newp] = [(d_new, int(price_of[newp[1]] * 0.6))]
    events.append((d_new, 540, "c", newp, history[newp][0][1]))
    events.sort(key=lambda e: (e[0], e[1], e[3]))
    feed: dict[str, list[dict]] = {}
    for d, m, op, (s, it), cost in events:
        lsn += rng.randrange(3, 40)
        ev = {"lsn": lsn, "op": op, "committed_at": ts(d, m), "table": "supplier_items",
              "key": {"supplier_code": s, "item_code": it},
              "after": None if op == "d" else {"supplier_code": s, "item_code": it, "unit_cost": money(cost)}}
        month = "2026-01" if d < date(2026, 2, 1) else d.strftime("%Y-%m")
        feed.setdefault(month, []).append(ev)
    # planted: the February file delivers one event twice (an at-least-once redelivery)
    feed["2026-02"].insert(3, dict(feed["2026-02"][2]))
    for month, evs in feed.items():
        p = OUT / "raw" / "cost_feed" / f"cost_feed_{month}.jsonl"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("".join(json.dumps(e, sort_keys=True) + "\n" for e in evs), encoding="utf-8", newline="\n")
    write_csv(OUT / "raw" / "supplier_items_initial.csv", ["supplier_code", "item_code", "unit_cost"],
              [[s, it, money(history[(s, it)][0][1])] for (s, it) in sorted(pairs)])

    def cost_on(item: str, d: date) -> int:
        h = history[(next(it["primary"] for it in items if it["item_code"] == item), item)]
        c = h[0][1]
        for vf, v in h:
            if vf <= d and v is not None:
                c = v
        return c

    # ------------------------------------------------------------ supplier API
    versions = []
    for i, s in enumerate(suppliers):
        versions.append({"supplier_code": s, "label": f"Supplier {s}", "region": REGIONS[i % 5],
                         "payment_terms_days": rng.choice([30, 45, 60]), "tier": rng.choice("ABC"),
                         "contact_email": f"{s.lower()}@example.invalid", "contact_phone": f"PH-S{i + 1:03d}-{rng.randrange(10, 99)}",
                         "updated_at": ts(date(2025, 12, 1), 480 + i)})
    current = {v["supplier_code"]: dict(v) for v in versions}
    for s in rng.sample(suppliers, 9):
        d = START + timedelta(days=rng.randrange(3, 88))
        v = dict(current[s])
        if rng.random() < 0.5:
            v["region"] = REGIONS[(REGIONS.index(v["region"]) + 2) % 5]
        else:
            v["payment_terms_days"] = {30: 45, 45: 60, 60: 30}[v["payment_terms_days"]]
        v["tier"] = {"A": "B", "B": "A", "C": "B"}[v["tier"]]
        v["updated_at"] = ts(d, rng.randrange(400, 1100))
        current[s] = v
        versions.append(v)
    # planted: one supplier changes twice in the same month
    s2 = sorted(current)[11]
    v = dict(current[s2]); v["tier"] = "C"; v["updated_at"] = ts(date(2026, 2, 9), 700); versions.append(v)
    v = dict(v); v["payment_terms_days"] = 60; v["updated_at"] = ts(date(2026, 2, 23), 700); versions.append(v)
    for s3, day in ((sorted(current)[20], 16), (sorted(current)[4], 24)):  # two changes in March
        v = dict(current[s3]); v["region"] = REGIONS[(REGIONS.index(v["region"]) + 1) % 5]
        v["updated_at"] = ts(date(2026, 3, day), 650); current[s3] = v; versions.append(v)
    # schema drift: from March the API also returns currency_code
    for v in versions:
        if v["updated_at"] >= DRIFT_FROM.isoformat():
            v["currency_code"] = "SAR"
    versions.sort(key=lambda v: (v["updated_at"], v["supplier_code"]))
    (OUT / "api").mkdir(parents=True, exist_ok=True)
    (OUT / "api" / "supplier_versions.json").write_text(json.dumps(versions, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")

    # ------------------------------------------------------------- order lines
    lines = []  # versions: dict with order_id, line_no, order_date, ..., status, updated_at(datetime str)
    oid = 0
    d = START
    while d <= END:
        n_orders = rng.randrange(40, 75) if d.weekday() != 4 else rng.randrange(10, 20)
        for _ in range(n_orders):
            oid += 1
            cust = rng.choices(customers, weights=weights)[0]["customer_code"]
            branch = rng.choice(BRANCHES)[0]
            late = branch == "BR-3" and rng.random() < 0.12
            enter_delay = rng.randrange(9, 24) if late else 0
            for ln in range(1, rng.randrange(2, 6)):
                it = rng.choice(items)
                qty = rng.choice([1, 1, 2, 2, 3, 4, 5, 6, 10, 12, 24])
                price = int(it["list_price"] * rng.uniform(0.96, 1.04))
                disc = rng.choice([0, 0, 0, 5, 10])
                base = {"order_id": f"SO-{oid:06d}", "line_no": ln, "order_date": d.isoformat(), "branch_code": branch,
                        "customer_code": cust, "item_code": it["item_code"], "qty": qty, "unit_price": price,
                        "discount_pct": disc, "channel": rng.choice(["rep", "phone", "web"])}
                first = dict(base, status="completed", updated_at=ts(d + timedelta(days=enter_delay), rng.randrange(420, 1200)))
                lines.append(first)
                r = rng.random()
                if r < 0.03:
                    lines.append(dict(base, status="cancelled", updated_at=ts(d + timedelta(days=enter_delay + rng.randrange(1, 6)), rng.randrange(420, 1200))))
                elif r < 0.06:
                    lines.append(dict(base, status="returned", updated_at=ts(d + timedelta(days=enter_delay + rng.randrange(6, 26)), rng.randrange(420, 1200))))
        d += timedelta(days=1)

    header = ["extract_id", "extracted_at", "order_id", "line_no", "order_date", "branch_code", "customer_code",
              "item_code", "qty", "unit_price", "discount_pct", "status", "updated_at"]
    prev = START
    for k, ex in enumerate(EXTRACT_DAYS, start=1):
        window = [ln for ln in lines if prev.isoformat() <= ln["updated_at"] < ex.isoformat()]
        window.sort(key=lambda ln: (ln["updated_at"], ln["order_id"], ln["line_no"]))
        drift = ex >= DRIFT_FROM
        rows = []
        for ln in window:
            row = [f"EX-{k:02d}", ts(ex, 120), ln["order_id"], ln["line_no"], ln["order_date"], ln["branch_code"],
                   ln["customer_code"], ln["item_code"], ln["qty"], money(ln["unit_price"]), ln["discount_pct"],
                   ln["status"], ln["updated_at"]]
            if drift:
                row.append(ln["channel"])
            rows.append(row)
        if ex == BAD_EXTRACT:  # planted: two rows the cleaned zone must quarantine
            rows[5][4] = "2026-02-30"
            rows[17][8] = -3
        h = header + (["channel"] if drift else [])
        write_csv(OUT / "raw" / "orders" / f"extract_{ex.isoformat()}.csv", h, rows)
        if ex == RESENT:  # planted: the same extract delivered again, later
            write_csv(OUT / "raw" / "orders" / f"extract_{ex.isoformat()}_r2.csv", h,
                      [[r[0], ts(ex, 570)] + r[2:] for r in rows])
        prev = ex

    # ------------------------------------------------------ the untrusted report
    # built the way the old spreadsheet did it: every extract row counted (re-sent copy and every
    # status version included), cost from the latest price list, months cut on extract date
    report: dict[str, list[int]] = {}
    latest_cost = {}
    for (s, it), h in history.items():
        vals = [v for _, v in h if v is not None]
        latest_cost[(s, it)] = vals[-1]
    prim = {it["item_code"]: it["primary"] for it in items}
    for f in sorted((OUT / "raw" / "orders").glob("extract_*.csv")):
        with f.open(encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                if r["order_date"] == "2026-02-30":
                    continue
                month = r["extracted_at"][:7]
                rev = round(int(r["qty"]) * round(float(r["unit_price"]) * 100) * (100 - int(r["discount_pct"])) / 100)
                cost = int(r["qty"]) * latest_cost[(prim[r["item_code"]], r["item_code"])]
                agg = report.setdefault(month, [0, 0])
                agg[0] += rev
                agg[1] += cost
    write_csv(OUT / "legacy_margin_report.csv", ["month", "revenue", "cost", "margin"],
              [[m, money(v[0]), money(v[1]), money(v[0] - v[1])] for m, v in sorted(report.items()) if m <= "2026-03"])

    # facts for the trainer's answer key (not secrets: the lab solutions find them)
    facts = {"orders": oid, "line_versions": len(lines), "resent_extract": RESENT.isoformat(),
             "bad_extract": BAD_EXTRACT.isoformat(), "dual_supplier_items": len(dual), "erase_customer": ERASE,
             "cost_feed_events": sum(len(v) for v in feed.values())}
    (OUT / "facts.json").write_text(json.dumps(facts, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(f"data written: {oid} orders, {len(lines)} line versions, {len(EXTRACT_DAYS)} extracts plus one re-sent copy")


if __name__ == "__main__":
    main()
