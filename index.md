---
course: "Modern Data Engineering"
code: "DEV-DAT-201"
version: "2027.1.0"
language: "en"
view: "trainee"
source: "https://sdaiaacademy.github.io/dev-dat-201/index.html"
---

# Modern Data Engineering

هندسة البيانات الحديثة

AI Engineering Track · 4 teaching days + capstone day · 36 hours · Level 200

Build a batch pipeline that can safely run twice: analytical SQL, incremental loads with history, a tested star schema under a contract, orchestrated into an open table format

Participants build one batch pipeline end to end for a fictional trading company whose margin report nobody trusts. They query raw extracts with analytical SQL, load an API and a database change feed incrementally, and model a star schema with a slowly changing supplier dimension. Tested transformations and an agreed data contract run under an orchestrator, and the result lands in an open table format that a second engine reads. All data is synthetic and deterministic. Log-based capture and streaming continue in DEV-DAT-203; contract versioning and observability in DEV-DAT-204.

**Who it is for:** Practitioners. Software, data and analytics engineers, BI developers and data modellers who move data from source systems to the people, models and agents that use it.

**Format:** Intensive: 4 teaching days and a capstone day, with guided pre-work and a tracked follow-up task

## The case study

**The trading company (fictional).** A wholesale distributor of commercial kitchen and catering supplies in one unnamed region, whose monthly margin report nobody trusts. Its sources are weekly sales extracts, a supplier API, a change feed of supplier costs and a customer file, all synthetic and generated with a fixed seed; every code is invented and no person is named.

## The course

### Day 1: Platform shapes and analytical SQL

Slides: https://sdaiaacademy.github.io/dev-dat-201/slides/day1.md

- **Session 1: Transactional and analytical systems, and ELT**
  - Distinguish transactional, warehouse, lake and lakehouse platforms by the workload each serves
  - Explain extract, load, transform and where each step runs
  - Query raw CSV extracts in place with a single-node engine
  - [Lab 1.1: Place the workloads, then read the extracts in place (30 min)](https://sdaiaacademy.github.io/dev-dat-201/labs/D1_1.ipynb)
- **Session 2: Raw, cleaned and served zones**
  - Separate raw, cleaned and served data by who may change and who may read each
  - Type raw text columns and send rows that fail into quarantine with a reason
  - Trace a served figure back to the raw rows it came from
  - [Lab 1.2: Build the three zones and quarantine bad rows (30 min)](https://sdaiaacademy.github.io/dev-dat-201/labs/D1_2.ipynb)
- **Session 3: Window functions and incremental predicates**
  - Keep the latest version of each record with ROW_NUMBER over a partition
  - Compute running and rolling figures with window frames
  - Select new and changed rows by update time, not by business date
  - [Lab 1.3: Query raw extracts with window functions (AI-off) (45 min)](https://sdaiaacademy.github.io/dev-dat-201/labs/D1_3.ipynb)
- **Session 4: Columnar files and partitioning**
  - Explain why columnar files read less than row files for analytical queries
  - Partition a table by the column most queries filter on
  - Measure files read and query time, and label timings as machine-dependent
  - [Lab 1.4: Partitioned Parquet: measure what a query reads (30 min)](https://sdaiaacademy.github.io/dev-dat-201/labs/D1_4.ipynb)

### Day 2: Ingestion and change

Slides: https://sdaiaacademy.github.io/dev-dat-201/slides/day2.md

- **Session 1: Schema drift and idempotent loads**
  - Design a file load whose re-run adds nothing
  - Record load state: what was loaded, when, and with which content hash
  - Absorb an added column by name without breaking earlier loads
  - [Lab 2.1: A file load that a re-run cannot double (30 min)](https://sdaiaacademy.github.io/dev-dat-201/labs/D2_1.ipynb)
- **Session 2: Change data capture, merge and slowly changing dimensions**
  - Page through an API with a cursor and a stored watermark
  - Apply a change feed in log order, at most once, deletes included
  - Keep type 2 history with validity ranges and a current flag
  - [Lab 2.2: Incremental API and change-feed loads with history (45 min)](https://sdaiaacademy.github.io/dev-dat-201/labs/D2_2.ipynb)
- **Session 3: Single node first, distributed when measured**
  - Estimate whether a workload fits one machine from its size and growth
  - Measure run time of one query on two single-node engines at growing sizes
  - State the evidence that would justify a distributed engine
  - [Lab 2.3: Measure two engines at three sizes (30 min)](https://sdaiaacademy.github.io/dev-dat-201/labs/D2_3.ipynb)
- **Session 4: Classifying fields and dropping what is not needed**
  - Classify every source field and record why
  - Drop or pseudonymise personal fields the margin report does not need
  - Test that no contact field reaches the served layer
  - [Lab 2.4: Classify every field, keep only what the report needs (30 min)](https://sdaiaacademy.github.io/dev-dat-201/labs/D2_4.ipynb)

### Day 3: Modelling, transformation and contracts

Slides: https://sdaiaacademy.github.io/dev-dat-201/slides/day3.md

- **Session 1: Grain, facts and dimensions**
  - Declare the grain of a fact table in one sentence
  - Join each fact row to the dimension version valid on its date
  - Detect a fan-out join by reconciling counts and sums
  - [Lab 3.1: Declare the grain and catch a fan-out (25 min)](https://sdaiaacademy.github.io/dev-dat-201/labs/D3_1.ipynb)
- **Session 2: Tests, environments and state-aware builds**
  - Build models as version-controlled SQL with tests and documentation
  - Run one project against a development and a production target
  - Rebuild only what changed with a state-aware selection
  - [Lab 3.2: Star schema as tested transformations (45 min)](https://sdaiaacademy.github.io/dev-dat-201/labs/D3_2.ipynb)
- **Session 3: Open contract standards**
  - Write a data contract in the Open Data Contract Standard
  - Record field classification in the contract
  - Compile the contract into checks that stop the build
  - [Lab 3.3: Write a contract and break it on purpose (40 min)](https://sdaiaacademy.github.io/dev-dat-201/labs/D3_3.ipynb)
- **Session 4: Verifying agent-written transformations**
  - Review a generated model against the grain, the tests and a reconciliation
  - Find a defect that passes the tests and write the missing test
  - Decide to accept, fix or reject, and record why
  - [Lab 3.4: Review an agent-written model (25 min)](https://sdaiaacademy.github.io/dev-dat-201/labs/D3_4.ipynb)

### Day 4: Orchestration and table formats

Slides: https://sdaiaacademy.github.io/dev-dat-201/slides/day4.md

- **Session 1: Retries, backfills and data-aware scheduling**
  - Express a pipeline as assets with dependencies
  - Backfill selected partitions after a late correction
  - Run work when its inputs change, not on a clock alone
  - [Lab 4.1: Monthly partitions and a one-month backfill (30 min)](https://sdaiaacademy.github.io/dev-dat-201/labs/D4_1.ipynb)
- **Session 2: Snapshots, schema evolution, time travel and compaction**
  - Explain how a table format turns files into versioned snapshots
  - Evolve a table's schema without rewriting old files
  - Query an earlier version and compact small files
  - [Lab 4.2: The mart as a Delta table (30 min)](https://sdaiaacademy.github.io/dev-dat-201/labs/D4_2.ipynb)
- **Session 3: Catalogues and multi-engine reads**
  - Explain what a catalogue adds to a table format
  - Recover a failed run by re-running an idempotent pipeline
  - Read a snapshot from a second engine through the table's log
  - [Lab 4.3: Orchestrate, fail, retry and read from a second engine (45 min)](https://sdaiaacademy.github.io/dev-dat-201/labs/D4_3.ipynb)
- **Session 4: Erasure through history and snapshots**
  - Find every place a customer's data survives: history rows, served tables and snapshots
  - Erase a customer so that time travel cannot bring them back
  - Record the erasure without recording the personal data
  - [Lab 4.4: Erase one customer everywhere (30 min)](https://sdaiaacademy.github.io/dev-dat-201/labs/D4_4.ipynb)

### Capstone: Capstone: the margin mart, re-run and defended

Slides: https://sdaiaacademy.github.io/dev-dat-201/slides/capstone.md

## Capstone

The margin mart from raw sources to an open table format, re-run by the assessor from a clean checkout and defended for ten minutes

**What you submit:** Individual. A public GitHub repository link: the margin mart for the capstone quarter (labs/capstone), from raw sources to a Delta table, rebuilt from a clean checkout by one command, with tests and a contract in the build, the classification register, run history with a failure and a clean re-run, and a README that reports row counts, test results and run times. The assessor re-runs it from a clean checkout before the defence: five minutes of talk, then five of questions in which the assessor injects a failure and the participant repairs it live.

**Rubric:**

- The margin mart is correct: the assessor's re-run from a clean checkout reproduces the reference figures: 25%
- Ingestion is incremental and idempotent: a repeated load leaves counts and type 2 history unchanged: 20%
- Transformations are tested and documented with lineage, and the contract with its classification is enforced in the build: 20%
- The orchestrated pipeline recovers by re-running, and a second engine reads the open table format's snapshot: 20%
- Defence: the decisions are explained, agent-written code is shown to be reviewed, and the injected failure is repaired live: 15%

## Outcomes

- **LO1** Distinguish transactional, warehouse, lake and lakehouse platforms and the workloads each serves, given five described workloads (Awareness) Evidence: a placement table matching the reference on four of five
- **LO2** Analyse raw extracts with window functions, deduplication and incremental predicates in analytical SQL, given extracts with duplicates and late records (Applied) Evidence: a notebook reproducing ten reference figures
- **LO3** Implement idempotent incremental loads from an API and a change feed, applying merges with type 2 history, given a paginated API and a repeated run of the same load (Applied) Evidence: run logs with identical counts and history after the repeat
- **LO4** Implement a dimensional model as version-controlled transformations with tests and documentation, given staging tables and the margin requirement (Applied) Evidence: passing tests and generated documentation showing lineage
- **LO5** Draft a data contract in an open standard and enforce it in the build, given a consumer's requirements and a seeded breaking change (Applied) Evidence: a contract file and a build that fails on the change
- **LO6** Build an orchestrated pipeline into an open table format that recovers from failure by re-running, given an injected mid-run failure (Performance) Evidence: run history with the failure, a clean retry and a second engine reading the snapshot

## Tools

- **Single-node analytical engine:** DuckDB, Polars
- **Ingestion:** dlt, plain Python with stored load state
- **Transformation framework and dataframe checks:** SQLMesh, dbt, Pandera
- **Data contract specification:** Open Data Contract Standard (ODCS), contract checks compiled to SQL tests
- **Orchestrator:** Dagster, Apache Airflow, Kestra
- **Open table format and catalogue:** Apache Iceberg with a REST catalogue, Delta Lake, DuckLake
- **Distributed engine (demonstration):** Apache Spark, Trino

## Prerequisites

- FND-DAT-101 SQL and Relational Data
- FND-PRG-102 Command Line, Git and Reproducible Environments
- Writes Python scripts that read and write files

## Sources

### Engines and files

- [DuckDB documentation](https://duckdb.org/docs/stable/)
- [DuckDB: the QUALIFY clause](https://duckdb.org/docs/stable/sql/query_syntax/qualify)
- [Polars user guide](https://docs.pola.rs/)
- [Apache Parquet documentation](https://parquet.apache.org/docs/)

### Modelling, transformation and contracts

- [Kimball Group: type 2, add new row](https://www.kimballgroup.com/data-warehouse-business-intelligence-resources/kimball-techniques/dimensional-modeling-techniques/type-2/)
- [dbt: data tests](https://docs.getdbt.com/docs/build/data-tests)
- [dbt: node selection syntax, state selection included](https://docs.getdbt.com/reference/node-selection/syntax)
- [Open Data Contract Standard (ODCS), repository](https://github.com/bitol-io/open-data-contract-standard)
- [Open Data Contract Standard (ODCS), documentation](https://bitol-io.github.io/open-data-contract-standard/latest/)

### Orchestration and table formats

- [Dagster: assets](https://docs.dagster.io/guides/build/assets)
- [Dagster: partitions and backfills](https://docs.dagster.io/guides/build/partitions-and-backfills)
- [Dagster: retries](https://docs.dagster.io/guides/build/ops/op-retries)
- [Delta Lake transaction log protocol](https://github.com/delta-io/delta/blob/master/PROTOCOL.md)
- [delta-rs, the Python and Rust library for Delta tables](https://delta-io.github.io/delta-rs/)

---

SDAIA Academy · AI Engineering Track · Modern Data Engineering

Course version 2027.1.0 · engine 1.0.0 · built 2026-12-08 · commit b2439be
