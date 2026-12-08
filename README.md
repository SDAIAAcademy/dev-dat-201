<!-- academy:title -->
# Modern Data Engineering

هندسة البيانات الحديثة

AI Engineering Track · SDAIA Academy · DEV-DAT-201 · Level 200

REPLACE: one line under the title: what participants can do after the course

Participants build one batch pipeline end to end for a fictional trading company whose margin report nobody trusts. They query raw extracts with analytical SQL, load an API and a database change feed incrementally, and model a star schema with a slowly changing supplier dimension. Tested transformations and an agreed data contract run under an orchestrator, and the result lands in an open table format that a second engine reads. All data is synthetic and deterministic. Log-based capture and streaming continue in DEV-DAT-203; contract versioning and observability in DEV-DAT-204.

**Format:** Intensive: 4 teaching days and a capstone day, with guided pre-work and a tracked follow-up task

**Course page:** https://sdaiaacademy.github.io/dev-dat-201/
<!-- /academy:title -->

## Outcomes

| | Outcomes | Level | Evidence |
|---|---|---|---|
| LO1 | Distinguish transactional, warehouse, lake and lakehouse platforms and the workloads each serves, given five described workloads | Awareness | a placement table matching the reference on four of five |
| LO2 | Analyse raw extracts with window functions, deduplication and incremental predicates in analytical SQL, given extracts with duplicates and late records | Applied | a notebook reproducing ten reference figures |
| LO3 | Implement idempotent incremental loads from an API and a change feed, applying merges with type 2 history, given a paginated API and a repeated run of the same load | Applied | run logs with identical counts and history after the repeat |
| LO4 | Implement a dimensional model as version-controlled transformations with tests and documentation, given staging tables and the margin requirement | Applied | passing tests and generated documentation showing lineage |
| LO5 | Draft a data contract in an open standard and enforce it in the build, given a consumer's requirements and a seeded breaking change | Applied | a contract file and a build that fails on the change |
| LO6 | Build an orchestrated pipeline into an open table format that recovers from failure by re-running, given an injected mid-run failure | Performance | run history with the failure, a clean retry and a second engine reading the snapshot |

<!-- academy:units -->
## Units

| Unit | Title | Sessions | Slides |
|---|---|---|---|
| Day 1 | REPLACE: the theme of this unit, in a few words | REPLACE: the title of Session 1; REPLACE: the title of Session 2; REPLACE: the title of Session 3; REPLACE: the title of Session 4 | [`slides/day1.html`](slides/day1.html) |
| Day 2 | REPLACE: the theme of this unit, in a few words | REPLACE: the title of Session 1; REPLACE: the title of Session 2; REPLACE: the title of Session 3; REPLACE: the title of Session 4 | [`slides/day2.html`](slides/day2.html) |
| Day 3 | REPLACE: the theme of this unit, in a few words | REPLACE: the title of Session 1; REPLACE: the title of Session 2; REPLACE: the title of Session 3; REPLACE: the title of Session 4 | [`slides/day3.html`](slides/day3.html) |
| Day 4 | REPLACE: the theme of this unit, in a few words | REPLACE: the title of Session 1; REPLACE: the title of Session 2; REPLACE: the title of Session 3; REPLACE: the title of Session 4 | [`slides/day4.html`](slides/day4.html) |
| Capstone | Capstone project presentations |  | [`slides/capstone.html`](slides/capstone.html) |
<!-- /academy:units -->

## Case study

**REPLACE: the name of the fictional organisation every lab works on.** REPLACE: two sentences on the case study and its synthetic data

<!-- academy:labs -->
## Labs

Every lab is a notebook in `labs/`. Open it in Google Colab from the course page, or run it locally with `uv`. Exercises raise `NotImplementedError` until they are done; the reference versions are in `labs/solutions/`.

| | Session | Lab | File |
|---|---|---|---|
| 1.1 | Day 1 · Session 1 | REPLACE: what participants build in lab 1.1 | [`D1_1.ipynb`](labs/D1_1.ipynb) |
| 1.2 | Day 1 · Session 2 | REPLACE: what participants build in lab 1.2 | [`D1_2.ipynb`](labs/D1_2.ipynb) |
| 1.3 | Day 1 · Session 3 | REPLACE: what participants build in lab 1.3 | [`D1_3.ipynb`](labs/D1_3.ipynb) |
| 1.4 | Day 1 · Session 4 | REPLACE: what participants build in lab 1.4 | [`D1_4.ipynb`](labs/D1_4.ipynb) |
| 2.1 | Day 2 · Session 1 | REPLACE: what participants build in lab 2.1 | [`D2_1.ipynb`](labs/D2_1.ipynb) |
| 2.2 | Day 2 · Session 2 | REPLACE: what participants build in lab 2.2 | [`D2_2.ipynb`](labs/D2_2.ipynb) |
| 2.3 | Day 2 · Session 3 | REPLACE: what participants build in lab 2.3 | [`D2_3.ipynb`](labs/D2_3.ipynb) |
| 2.4 | Day 2 · Session 4 | REPLACE: what participants build in lab 2.4 | [`D2_4.ipynb`](labs/D2_4.ipynb) |
| 3.1 | Day 3 · Session 1 | REPLACE: what participants build in lab 3.1 | [`D3_1.ipynb`](labs/D3_1.ipynb) |
| 3.2 | Day 3 · Session 2 | REPLACE: what participants build in lab 3.2 | [`D3_2.ipynb`](labs/D3_2.ipynb) |
| 3.3 | Day 3 · Session 3 | REPLACE: what participants build in lab 3.3 | [`D3_3.ipynb`](labs/D3_3.ipynb) |
| 3.4 | Day 3 · Session 4 | REPLACE: what participants build in lab 3.4 | [`D3_4.ipynb`](labs/D3_4.ipynb) |
| 4.1 | Day 4 · Session 1 | REPLACE: what participants build in lab 4.1 | [`D4_1.ipynb`](labs/D4_1.ipynb) |
| 4.2 | Day 4 · Session 2 | REPLACE: what participants build in lab 4.2 | [`D4_2.ipynb`](labs/D4_2.ipynb) |
| 4.3 | Day 4 · Session 3 | REPLACE: what participants build in lab 4.3 | [`D4_3.ipynb`](labs/D4_3.ipynb) |
| 4.4 | Day 4 · Session 4 | REPLACE: what participants build in lab 4.4 | [`D4_4.ipynb`](labs/D4_4.ipynb) |
<!-- /academy:labs -->

## Capstone

The margin mart from raw sources to an open table format, re-run by the assessor from a clean checkout and defended for ten minutes

**Submission:** REPLACE: what participants submit and how: a public repository link, or a shared folder for a course without code

## Prerequisites

- FND-DAT-101 SQL and Relational Data
- FND-PRG-102 Command Line, Git and Reproducible Environments
- Writes Python scripts that read and write files

<!-- academy:tools -->
## Tools

Each line is a capability; the examples are interchangeable.

- **Single-node analytical engine:** DuckDB, Polars
- **Ingestion:** dlt, plain Python with stored load state
- **Transformation framework and dataframe checks:** SQLMesh, dbt, Pandera
- **Data contract specification:** Open Data Contract Standard (ODCS), contract checks compiled to SQL tests
- **Orchestrator:** Dagster, Apache Airflow, Kestra
- **Open table format and catalogue:** Apache Iceberg with a REST catalogue, Delta Lake, DuckLake
- **Distributed engine (demonstration):** Apache Spark, Trino
<!-- /academy:tools -->

<!-- academy:sources -->
## Sources

- REPLACE: every source the course cites, with its address, in course.json under "sources"; this list is written from there
<!-- /academy:sources -->

### National references

- Personal Data Protection Law (PDPL): REPLACE: the address of the official text
- NDMO Data Management and Personal Data Protection Standards: REPLACE: the address of the official text
- NDMO Data Classification Policy: REPLACE: the address of the official text
