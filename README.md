<!-- academy:title -->
# Modern Data Engineering

هندسة البيانات الحديثة

AI Engineering Track · SDAIA Academy · DEV-DAT-201 · Level 200

Build a batch pipeline that can safely run twice: analytical SQL, incremental loads with history, a tested star schema under a contract, orchestrated into an open table format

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
| Day 1 | Platform shapes and analytical SQL | Transactional and analytical systems, and ELT; Raw, cleaned and served zones; Window functions and incremental predicates; Columnar files and partitioning | [`slides/day1.html`](slides/day1.html) |
| Day 2 | Ingestion and change | Schema drift and idempotent loads; Change data capture, merge and slowly changing dimensions; Single node first, distributed when measured; Classifying fields and dropping what is not needed | [`slides/day2.html`](slides/day2.html) |
| Day 3 | Modelling, transformation and contracts | Grain, facts and dimensions; Tests, environments and state-aware builds; Open contract standards; Verifying agent-written transformations | [`slides/day3.html`](slides/day3.html) |
| Day 4 | Orchestration and table formats | Retries, backfills and data-aware scheduling; Snapshots, schema evolution, time travel and compaction; Catalogues and multi-engine reads; Erasure through history and snapshots | [`slides/day4.html`](slides/day4.html) |
| Capstone | Capstone: the margin mart, re-run and defended |  | [`slides/capstone.html`](slides/capstone.html) |
<!-- /academy:units -->

## Case study

The whole course follows one case: **the trading company (fictional)**, a wholesale distributor of
commercial kitchen and catering supplies in one unnamed region, whose monthly margin report nobody
trusts. It has no name, and neither do its region, branches, products or people: branches are
`BR-1` to `BR-3` in the labs' first quarter and `BR-1` to `BR-4` in the capstone's second, and
suppliers, items, customers and orders carry invented codes (`SUP-`, `IT-`,
`CU-`, `OR-`). Its sources are weekly sales extracts, a supplier API, a change feed of supplier
costs and a customer file. All of it is synthetic, generated with a fixed seed by
`labs/prepare_data.py` and `labs/ref.py`; contact fields are format-invalid placeholders
(`PH-` codes and addresses at `example.invalid`). Nothing is downloaded: every lab builds its own
data in seconds.

<!-- academy:labs -->
## Labs

Every lab is a notebook in `labs/`. Open it in Google Colab from the course page, or run it locally with `uv`. Exercises raise `NotImplementedError` until they are done; the reference versions are in `labs/solutions/`.

| | Session | Lab | File |
|---|---|---|---|
| 1.1 | Day 1 · Session 1 | Place the workloads, then read the extracts in place | [`D1_1.ipynb`](labs/D1_1.ipynb) |
| 1.2 | Day 1 · Session 2 | Build the three zones and quarantine bad rows | [`D1_2.ipynb`](labs/D1_2.ipynb) |
| 1.3 | Day 1 · Session 3 | Query raw extracts with window functions (AI-off) | [`D1_3.ipynb`](labs/D1_3.ipynb) |
| 1.4 | Day 1 · Session 4 | Partitioned Parquet: measure what a query reads | [`D1_4.ipynb`](labs/D1_4.ipynb) |
| 2.1 | Day 2 · Session 1 | A file load that a re-run cannot double | [`D2_1.ipynb`](labs/D2_1.ipynb) |
| 2.2 | Day 2 · Session 2 | Incremental API and change-feed loads with history | [`D2_2.ipynb`](labs/D2_2.ipynb) |
| 2.3 | Day 2 · Session 3 | Measure two engines at three sizes | [`D2_3.ipynb`](labs/D2_3.ipynb) |
| 2.4 | Day 2 · Session 4 | Classify every field, keep only what the report needs | [`D2_4.ipynb`](labs/D2_4.ipynb) |
| 3.1 | Day 3 · Session 1 | Declare the grain and catch a fan-out | [`D3_1.ipynb`](labs/D3_1.ipynb) |
| 3.2 | Day 3 · Session 2 | Star schema as tested transformations | [`D3_2.ipynb`](labs/D3_2.ipynb) |
| 3.3 | Day 3 · Session 3 | Write a contract and break it on purpose | [`D3_3.ipynb`](labs/D3_3.ipynb) |
| 3.4 | Day 3 · Session 4 | Review an agent-written model | [`D3_4.ipynb`](labs/D3_4.ipynb) |
| 4.1 | Day 4 · Session 1 | Monthly partitions and a one-month backfill | [`D4_1.ipynb`](labs/D4_1.ipynb) |
| 4.2 | Day 4 · Session 2 | The mart as a Delta table | [`D4_2.ipynb`](labs/D4_2.ipynb) |
| 4.3 | Day 4 · Session 3 | Orchestrate, fail, retry and read from a second engine | [`D4_3.ipynb`](labs/D4_3.ipynb) |
| 4.4 | Day 4 · Session 4 | Erase one customer everywhere | [`D4_4.ipynb`](labs/D4_4.ipynb) |
<!-- /academy:labs -->

## Capstone

The margin mart from raw sources to an open table format, re-run by the assessor from a clean checkout and defended for ten minutes

**Submission:** Individual. A public GitHub repository link: the margin mart for the capstone
quarter (`labs/capstone`), from raw sources to a Delta table, rebuilt from a clean checkout by one
command, with tests and a contract in the build, the classification register, run history with a
failure and a clean re-run, and a README that reports row counts, test results and run times. The
assessor re-runs it from a clean checkout before the defence: five minutes of talk, then five of
questions in which the assessor injects a failure and the participant repairs it live.

The brief, the business rules and the raw data are in [labs/capstone/](labs/capstone/BRIEF.md):
the second quarter of the case, with ten planted problems (overlapping and re-sent extracts, a
renamed column, rows for quarantine, partial returns, a gap in a cost snapshot, a change of primary
supplier, a duplicated feed event, a free-text field with personal data, and an erasure request).

### Capstone rubric

Each criterion is marked once, on its own evidence; a defect is marked where its cause lies and
never again under a later criterion.

| Criterion | Weight | Marked on |
|---|---|---|
| The margin mart is correct: the assessor's re-run from a clean checkout reproduces the reference figures | 25 | the twelve rows (three months by four branches) against the reference, to the cent |
| Ingestion is incremental and idempotent: a repeated load leaves counts and type 2 history unchanged | 20 | the run log of a second run; type 2 history for suppliers, item costs, items and customers |
| Transformations are tested and documented with lineage, and the contract with its classification is enforced in the build | 20 | grain tests and reconciliation; the ODCS contract for the mart and the customer dimension, every field classified (the classification is marked here only) |
| The orchestrated pipeline recovers by re-running, and a second engine reads the open table format's snapshot | 20 | run history with a failure and a clean re-run; the second engine reading the table's log; the erasure carried through history and snapshots (the erasure is marked here only) |
| Defence: the decisions are explained, agent-written code is shown to be reviewed, and the injected failure is repaired live | 15 | 5 for the explanation of the grain, one history decision and one cost rule; 5 for one piece of agent-written code and how it was checked; 5 for the live repair proved equal to a clean run |

The mark bands, the failures to inject and the reference figures are in the trainer pack (below),
not in this repository.

## Prerequisites

- FND-DAT-101 SQL and Relational Data
- FND-PRG-102 Command Line, Git and Reproducible Environments
- Writes Python scripts that read and write files

## Hours

The entry's hours, minute by minute: instruction 7 h (420 min), lab 9 h (540), guided self-study
10 h (600), assessment 2 h (120), capstone 8 h (480); 36 h in all.

| Part | Minutes | Plan |
|---|---|---|
| Instruction | 420 | 105 a teaching day: the `data-minutes` of each day's slides add up to 105 (`node academy.mjs check` verifies them) |
| Labs | 540 | 135 a teaching day: Day 1 30 + 30 + 45 + 30; Day 2 30 + 45 + 30 + 30; Day 3 25 + 45 + 40 + 25; Day 4 30 + 30 + 45 + 30 |
| Guided self-study | 600 | pre-work 120 (set up the laptop, run Lab 1.1's first cell, a SQL refresher on joins and GROUP BY); 60 after each of Days 1, 2 and 3 (finish the stretch tasks, the practice questions of the day); capstone plan 60 (read the brief and every raw file, write the design); the tracked follow-up task 240 |
| Assessment | 120 | the supervised AI-off check, two parts of 60 |
| Capstone | 480 | tracked build 180, between Day 4 and the capstone day; capstone day 300: opening 15, preparation 45, sixteen defences of 10 with 2-minute changeovers 192, review 28, follow-up brief 20 |

Each teaching day is 240 minutes of class time (105 + 135), breaks not included. The capstone day
plan assumes a cohort of sixteen; with fewer participants it ends earlier.

## Assessment

As the catalog entry sets it:

- Supervised AI-off check: SQL and merge logic on short excerpts (20%)
- Graded labs (30%)
- Capstone repository on a five-criterion rubric with defence (50%)

**Passing:** 70% overall and at least 60% on both the check and the capstone

**Authenticity:** Assessor re-run, commit history and run logs; a live repair of a failure the assessor injects

**Certificate:** completion with assessed work

The graded labs are the entry's five lab lines: Labs 1.3, 2.2, 3.2, 3.3 and 4.3. The other eleven
labs are additions of this course and are not graded. `assessments/bank.json` holds 24 practice
questions, four for each outcome; they are not part of the grade.

## AI policy

As the catalog entry sets it: AI-off for the supervised check and the first SQL lab. AI-tutor in
the other labs. AI-full in the capstone, where the participant reviews and defends any
agent-written code.

The first SQL lab is Lab 1.3, *Query raw extracts with window functions (AI-off)*. Every other lab
is AI-tutor: an assistant may explain an error or an idea; it does not write the solution.

## Responsible use

As the catalog entry sets it: Participants classify every source field, drop or pseudonymise
personal fields the report does not need, record the classification in the contract, and check
that a deleted customer leaves the served tables, including history rows and table snapshots kept
for time travel.

Lab 2.4 classifies the fields and pseudonymises the customer code with a keyed hash; Lab 3.3 puts
the classification in the contract; Lab 4.4 erases one customer from history rows and from the
Delta table's snapshots, then vacuums and shows what remains (two log files still hold one of
the customer's version keys in their file statistics, which the lab reports instead of hiding).

## What is not written, and what did not run

- **Not written: the supervised check paper and its key** (two parts of 60 minutes, SQL and merge
  logic on short excerpts). The practice bank is not the paper.
- **Not written: graded-lab variants.** The five graded labs are graded on the published
  notebooks, and their solutions are public, so a participant could copy one. Until variants are
  written, the trainer marks each graded run in class and asks the participant to explain one
  step of their own code; the decks' notes say so. Authenticity rests on the supervised check and
  on the capstone's re-run and live repair, which together carry 70% of the grade.
- **Ran end to end:** all sixteen solution notebooks, in full mode, and all sixteen participant
  notebooks (exercises not done, so their checks print "not yet" or nothing), on Windows AMD64,
  14 logical CPUs, Python 3.12. No lab calls a model.
- **Not run: a distributed engine.** Day 2 describes one (Spark, Trino) and does not run it: the
  course machine has no Java runtime, and the case data is too small to show a benefit.
- **Not run: a catalogue service.** Day 4 explains catalogues; Lab 4.3 reads the Delta table by its
  folder and its log.
- **The capstone has no reference solution.** Its reference figures were computed twice, by the
  generator and by an independent script that reads only the raw files and the brief's rules; the
  two agree on all twelve rows.

## Trainer pack

The capstone key (`capstone_key.json`), the data generator, the independent key check and the
marking rubric with its mark bands and injected failures are kept outside this repository, in the
trainer pack, so that the reference figures stay private. Ask the course owner for it.

## This course's own choices

Where the entry is silent, the course decides; these are its own rules, not the entry's:

- Lab 4.4 and Day 4 Session 4 (*Erasure through history and snapshots*) are an addition: the entry
  lists three Day 4 topics, and the responsible-use statement asks for the erasure.
- Labs 1.1, 1.2, 1.4, 2.1, 2.3, 2.4, 3.1, 3.4, 4.1, 4.2 and 4.4 are additions to the entry's lab
  lines and are marked so in their summaries.
- The classification scheme uses the four levels of the NDMO Data Classification Policy as the
  company's own scheme; that policy applies to public entities, and the trading company is not one.
- The contract compiler (`labs/contract.py`) is the course's own: it turns an ODCS v3.2.0 contract
  into dbt tests. Its schema test allows added columns and fails on removed or retyped ones.
- A record first seen in a load is valid from 2000-01-01 in its type 2 history, so that facts
  dated before the first load still join.
- A late line is one whose first version is recorded more than seven days after its order date.
- The checks compare digests and print only PASS or "not yet", never a value. The digests are not
  secret: their prefix is public, so a check with a small answer space can be found by trying every
  value. They hold practice and lab answers only, whose solutions are public anyway; nothing of the
  capstone or the supervised check is in them.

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
<!-- /academy:sources -->

### National references

The course cites only the passages below, read in the official English texts.

- **Personal Data Protection Law (PDPL)**, https://sdaia.gov.sa/en/SDAIA/about/Documents/PersonalDataProtectionLaw.pdf.
  Article 1(7) defines Destruction as an action that makes personal data "unreadable and
  irretrievable, or impossible to identify the related Data Subject"; Article 4(5) gives the data
  subject the right to request destruction, in the cases that article sets out; Article 11(3)
  limits collection to the minimum necessary; Articles 11(4) and 18(1) require destruction once the
  data is no longer necessary. Used in Lab 2.4 (dropping fields) and Lab 4.4 (erasure).
- **NDMO Data Management and Personal Data Protection Standards**, https://sdaia.gov.sa/en/SDAIA/about/Documents/DataManagementPersonalDataProtectionStandards.pdf.
  PDP.4.2 lists the data subject's rights, the right to erasure among them. Used in Lab 4.4.
- **NDMO Data Classification Policy**, https://sdaia.gov.sa/en/SDAIA/about/Documents/DataClassificationPolicy.pdf.
  Four levels: Top Secret, Secret, Restricted and Public. Its scope is data of public entities;
  the course borrows the levels as the trading company's own scheme (see above). Used in Lab 2.4
  and Lab 3.3.

The addresses of the tool documentation above were checked to resolve on 8 December 2026.
