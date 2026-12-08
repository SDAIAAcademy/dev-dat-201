"""Compile an Open Data Contract Standard (ODCS v3) contract into dbt tests that run in the build.

    import contract
    doc = contract.load(text_or_path)
    problems = contract.validate(doc)                 # [] when the contract has what this course needs
    files = contract.compile_to_dbt(doc, project)     # writes the tests; returns the paths written

This is the course's own small compiler, written for the labs: it covers the parts of ODCS the
labs use, not the whole standard. What it turns into tests:

- every property: a schema check that the column exists with its physicalType (added columns pass,
  a removed, renamed or retyped column fails);
- required: true -> not_null; unique: true -> unique; primaryKey on several properties -> one
  test that the combination is unique;
- quality, type library: nullValues, duplicateValues and rowCount with mustBe, mustBeGreaterThan,
  mustBeGreaterOrEqualTo, mustBeLessThan or mustBeLessOrEqualTo;
- quality, type sql: the query (with ${object} for the table) compared the same way.

Classification is not a test: it is copied into the model's documentation, where the catalogue
and the reviewers read it.
"""
from __future__ import annotations

from pathlib import Path

import yaml

OPS = {"mustBe": "=", "mustNotBe": "<>", "mustBeGreaterThan": ">", "mustBeGreaterOrEqualTo": ">=",
       "mustBeLessThan": "<", "mustBeLessOrEqualTo": "<="}
LOGICAL = {"string", "date", "timestamp", "time", "number", "integer", "object", "array", "boolean"}


def load(src) -> dict:
    text = Path(src).read_text(encoding="utf-8") if isinstance(src, Path) else src
    return yaml.safe_load(text)


def validate(doc: dict) -> list[str]:
    """The fields this course requires, checked by hand; [] means none is missing."""
    p = []
    if doc.get("apiVersion") != "v3.2.0":
        p.append("apiVersion must be v3.2.0")
    if doc.get("kind") != "DataContract":
        p.append("kind must be DataContract")
    for k in ["id", "version", "status", "schema"]:
        if k not in doc:
            p.append(f"missing {k}")
    for obj in doc.get("schema", []):
        if not obj.get("name"):
            p.append("a schema object has no name")
        for prop in obj.get("properties", []):
            n = prop.get("name", "?")
            if prop.get("logicalType") not in LOGICAL:
                p.append(f"{n}: logicalType must be one of {sorted(LOGICAL)}")
            if not prop.get("physicalType"):
                p.append(f"{n}: physicalType is needed to check the built column's type")
            if not prop.get("classification"):
                p.append(f"{n}: no classification")
        for q in obj.get("quality", []):
            if q.get("type") not in ("library", "sql"):
                p.append(f"quality rule {q.get('name', '?')}: type must be library or sql")
            if not any(op in q for op in OPS):
                p.append(f"quality rule {q.get('name', '?')}: no comparison (mustBe, mustBeGreaterThan, ...)")
    return p


def _compare(q: dict) -> str:
    for op, sql in OPS.items():
        if op in q:
            return f"{sql} {q[op]}"
    raise ValueError(f"no comparison in {q}")


def _metric_sql(q: dict, table: str, column: str | None) -> str:
    m = q.get("metric")
    if m == "rowCount":
        return f"select count(*) from {table}"
    if m == "nullValues":
        return f"select count(*) from {table} where {column} is null"
    if m == "duplicateValues":
        return f"select count(*) - count(distinct {column}) from {table}"
    raise ValueError(f"metric {m} is not supported by this compiler")


def compile_to_dbt(doc: dict, project: Path) -> list[Path]:
    """Write models/contract/<model>.yml and tests/contract_<model>_*.sql into the dbt project."""
    project = Path(project)
    written = []
    (project / "models" / "contract").mkdir(parents=True, exist_ok=True)
    (project / "tests").mkdir(parents=True, exist_ok=True)
    for obj in doc["schema"]:
        model = obj.get("physicalName", obj["name"])
        ref = "{{ ref('" + model + "') }}"
        tests: dict[str, str] = {}
        columns = []
        expected = []
        keys = [p["name"] for p in sorted(obj["properties"], key=lambda p: p.get("primaryKeyPosition", 0)) if p.get("primaryKey")]
        for prop in obj["properties"]:
            col = {"name": prop["name"], "description": prop.get("description", ""),
                   "meta": {"classification": prop.get("classification"), "logicalType": prop.get("logicalType"),
                            "criticalDataElement": bool(prop.get("criticalDataElement", False))}}
            t = []
            if prop.get("required"):
                t.append("not_null")
            if prop.get("unique"):
                t.append("unique")
            if t:
                col["data_tests"] = t
            columns.append(col)
            expected.append((prop["name"].lower(), str(prop["physicalType"]).upper().replace(" ", "")))
            for i, q in enumerate(prop.get("quality", []), 1):
                sql = q["query"].replace("${object}", ref) if q.get("type") == "sql" else _metric_sql(q, ref, prop["name"])
                tests[f"{prop['name']}_q{i}"] = f"select * from ({sql}) t(v) where not (v {_compare(q)})"
        rows = ",\n    ".join(f"('{n}', '{t}')" for n, t in expected)
        tests["schema"] = (
            "-- Every column the contract promises exists with its type; added columns are allowed.\n"
            f"-- depends_on: {ref}\n"
            f"with expected(column_name, data_type) as (values\n    {rows})\n"
            "select e.column_name, e.data_type as promised, c.data_type as built\n"
            "from expected e left join information_schema.columns c\n"
            f"  on lower(c.column_name) = e.column_name and c.table_name = '{model}'\n"
            "  and c.table_schema = '{{ target.schema }}'\n"
            "where c.column_name is null or replace(upper(c.data_type), ' ', '') <> e.data_type")
        if len(keys) > 1:
            k = ", ".join(keys)
            tests["primary_key"] = f"select {k}, count(*) from {ref} group by {k} having count(*) > 1"
        for i, q in enumerate(obj.get("quality", []), 1):
            sql = q["query"].replace("${object}", ref) if q.get("type") == "sql" else _metric_sql(q, ref, None)
            tests[f"q{i}"] = f"select * from ({sql}) t(v) where not (v {_compare(q)})"
        yml = {"version": 2, "models": [{"name": model, "description": (doc.get("description") or {}).get("purpose", ""),
                                         "meta": {"contract_id": doc["id"], "contract_version": doc["version"]},
                                         "columns": columns}]}
        path = project / "models" / "contract" / f"{model}.yml"
        path.write_text("# Written by labs/contract.py from the contract; edit the contract, not this file.\n"
                        + yaml.safe_dump(yml, sort_keys=False), encoding="utf-8", newline="\n")
        written.append(path)
        for name, sql in tests.items():
            tp = project / "tests" / f"contract_{model}_{name}.sql"
            tp.write_text(f"-- From contract {doc['id']} {doc['version']}\n{sql}\n", encoding="utf-8", newline="\n")
            written.append(tp)
    return written


def drop_model_entry(yml_path: Path, model: str):
    """Remove one model's entry from a properties file, so that the contract's file can own it."""
    d = yaml.safe_load(Path(yml_path).read_text(encoding="utf-8"))
    d["models"] = [m for m in d["models"] if m["name"] != model]
    Path(yml_path).write_text(yaml.safe_dump(d, sort_keys=False), encoding="utf-8", newline="\n")
