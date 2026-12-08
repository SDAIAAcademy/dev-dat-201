---
course: "Modern Data Engineering"
code: "DEV-DAT-201"
version: "2027.1.0"
deck: "day4"
day: 4
language: "en"
view: "trainee"
source: "https://sdaiaacademy.github.io/dev-dat-201/slides/day4.html"
---

# Modern Data Engineering

## Day 4: Orchestration and table formats

A pipeline that recovers by running again, into tables a second engine reads

#### [day4#title] Orchestration and table formats

*SDAIA Academy · Modern Data Engineering*

Day 4: A pipeline that recovers by running again, into tables a second engine reads

AI Engineering Track · 4 teaching days + capstone day · 4 sessions · 4 labs · DEV-DAT-201

#### [day4#agenda] Orchestration and table formats

*Today*

- **Session 1 · Retries, backfills and data-aware scheduling**: Assets with dependencies, partitions you can backfill, and runs triggered by changed inputs
- **Session 2 · Snapshots, schema evolution, time travel and compaction**: Files plus a transaction log make a table: versions, new columns, reads of the past and fewer small files
- **Session 3 · Catalogues and multi-engine reads**: One table, several engines: a catalogue names it, the log defines each snapshot, and a failed run is repaired by running again
- **Session 4 · Erasure through history and snapshots**: A deleted customer must leave the served tables, the history rows and every snapshot kept for time travel

#### [day4#check-review-day3] Which change can ship under contract version 1?

*Review of Day 3*

**Question:** The stock-on-hand contract (1.0.0) promises `stock_date` DATE, `item_code` VARCHAR and `units` INTEGER.

- A. Rename item_code to sku
- B. Add a column reorder_level
- C. Make units DECIMAL(12,3)
- D. Store stock_date as text 'YYYY-MM-DD'

### Session 1: Retries, backfills and data-aware scheduling

#### [day4#s1] Retries, backfills and data-aware scheduling

*Session 1*

- Express a pipeline as assets with dependencies
- Backfill selected partitions after a late correction
- Run work when its inputs change, not on a clock alone

#### [day4#why-orchestrate] An orchestrator knows what depends on what, what ran and what failed

*Beyond a timetable*

- **A clock alone.** Runs each script at a time. Does not know that the mart needs the sources first, or that last night's run failed half-way.
- **An orchestrator.** Runs steps in dependency order, records every run and its outputs, retries, and backfills the parts that need it.

#### [day4#assets] Declare the tables you want; dependencies follow from what each one reads

*Software-defined assets*

```python
# file: python · the stock pipeline, a parallel example
import dagster as dg

@dg.asset
def stock_movements() -> None: ...            # load the warehouse files

@dg.asset(deps=[stock_movements])
def stock_on_hand_daily() -> None: ...        # rebuild the daily table

dg.materialize([stock_movements, stock_on_hand_daily])
```

#### [day4#partitions] One asset, one partition per period, each materialised on its own

*Partitions*

```python
# file: python
weeks = dg.StaticPartitionsDefinition(["2025-W01", "2025-W02", "2025-W03"])

@dg.asset(partitions_def=weeks)
def stock_on_hand_weekly(context) -> None:
    week = context.partition_key      # replace this week only
    ...
```

- Partition by the business date, so a late record lands in the period it belongs to.
- Each partition is replaced as a whole, so re-running one is safe.

#### [day4#retries] A retry is only safe when the step is idempotent

*Retries*

```python
# file: python
@dg.asset(retry_policy=dg.RetryPolicy(max_retries=2, delay=30))
def stock_movements() -> None: ...
```

- Transient faults (a dropped connection, a busy API) pass on the second try.
- A step that appends on every attempt turns each retry into duplicates.

#### [day4#backfill] Re-run the partitions whose inputs changed, not the whole history

*Backfills*

1. **Record** a fingerprint of each partition's input at materialisation
2. **Compare** with the input now
3. **Backfill** the partitions that differ

#### [day4#data-aware] Run when the inputs change, not only when the clock says

*Data-aware scheduling*

- **Sensors** watch something outside (a new file, a source's watermark) and start a run.
- **Automation conditions** materialise an asset when its upstream assets were updated.
- A schedule remains as the safety net: the latest time a run must have happened.

#### [day4#check-backfill] What should the backfill run?

*Checkpoint*

**Question:** The weekly stock asset has partitions W01 to W12. A corrected count for W03 arrived today, in today's file. Fingerprints: W03 differs from its last materialisation, all others match.

- A. All twelve weeks, to be safe
- B. This week's partition, W12
- C. W03 and every week after it
- D. W03 only

#### [day4#lab-4-1] Monthly partitions and a one-month backfill

Lab 4.1 · 30 min

Addition to the entry's lab lines: define the monthly margin as a partitioned asset, materialise the quarter, apply a late correction to January and backfill only the months whose inputs changed.

[D4_1.ipynb](https://sdaiaacademy.github.io/dev-dat-201/labs/D4_1.ipynb)

- [ ] Define the monthly partitioned asset (7 min)
- [ ] Materialise three months and read their metadata (6 min)
- [ ] Apply the late correction (4 min)
- [ ] Find the months whose input fingerprint changed (7 min)
- [ ] Backfill those months only (6 min)
- [ ] ✱ Stretch: Add a retry policy with a delay and show its events in the run's log.

### Session 2: Snapshots, schema evolution, time travel and compaction

#### [day4#s2] Snapshots, schema evolution, time travel and compaction

*Session 2*

- Explain how a table format turns files into versioned snapshots
- Evolve a table's schema without rewriting old files
- Query an earlier version and compact small files

#### [day4#debrief-4-1] One correction, one month backfilled, two months untouched

*Debrief of Lab 4.1*

| Month | Materialisations | Lines after |
| --- | --- | --- |
| 2026-01 | 2 | 3,380 |
| 2026-02 | 1 | 3,176 |
| 2026-03 | 1 | 3,746 |

#### [day4#files-not-tables] A folder of files has no versions, no schema and no safe concurrent writes

*The lake's problem*

- A reader during a write sees half the new files.
- Nobody can say which files made up yesterday's table.
- A file with an extra column is just another file.

#### [day4#transaction-log] Each commit is a numbered JSON file listing files added and removed

*Delta Lake's transaction log*

```bash
# file: stock/_delta_log/
00000000000000000000.json   add part-a.parquet
00000000000000000001.json   add part-b.parquet
00000000000000000002.json   remove part-a, part-b
                            add part-c.parquet
```

- Version *n* = replay commits 0 to *n*: the files added and not yet removed.
- A commit appears whole or not at all, so readers never see half a write.
- The log also holds the schema and per-file statistics.

#### [day4#schema-evolution] The table's schema grows by a commit; old files are never rewritten

*Schema evolution*

A write with a new column is refused unless the writer allows the schema to merge. After that, rows from older files read the new column as NULL, which is true: they never had it.

#### [day4#time-travel] Any version whose files still exist can be read again

*Time travel*

```python
# file: python · stock table
from deltalake import DeltaTable
DeltaTable("lake/stock").version()                       # latest, for example 12
DeltaTable("lake/stock", version=3).to_pyarrow_table()   # as it was at version 3
```

#### [day4#compaction] Frequent small writes leave many small files; compaction rewrites them into few

*Small files*

- Each file costs an open and a footer read; thousands of tiny files are slow.
- Compaction is a commit: new large files added, small ones removed, rows unchanged.
- The removed files stay on disk for time travel until a vacuum.

#### [day4#vacuum] Vacuum deletes files no longer in the table once they are older than the retention

*Vacuum and retention*

- It frees storage, and ends time travel to the versions that needed those files.
- A retention period (a week by default) protects readers that are still running.
- Zero retention needs the safety check switched off, on purpose.

#### [day4#check-delta] Can version 3 still be read?

*Checkpoint*

**Question:** The stock table is at version 12. Version 10 was a compaction. Nobody has vacuumed. An auditor asks for the table as it was at version 3.

- A. Yes: its files are marked removed in the log but are still on disk
- B. No: compaction deleted the old files
- C. No: only the latest version is kept
- D. Only from a backup of the folder

#### [day4#lab-4-2] The mart as a Delta table

Lab 4.2 · 30 min

Addition to the entry's lab lines: write the order-line fact to Delta Lake, add March with a new column, read an earlier version, compact the small files and read the table's history.

[D4_2.ipynb](https://sdaiaacademy.github.io/dev-dat-201/labs/D4_2.ipynb)

- [ ] Write January and February (5 min)
- [ ] Add March with the new channel column (7 min)
- [ ] Read version 0 and the latest version (6 min)
- [ ] Compact and compare file counts (7 min)
- [ ] Read the history and explain each commit (5 min)
- [ ] ✱ Stretch: Vacuum a copy with zero retention and show what time travel loses.

### Session 3: Catalogues and multi-engine reads

#### [day4#s3] Catalogues and multi-engine reads

*Session 3*

- Explain what a catalogue adds to a table format
- Recover a failed run by re-running an idempotent pipeline
- Read a snapshot from a second engine through the table's log

#### [day4#debrief-4-2] Eleven commits, eleven files compacted to three, version 0 still readable

*Debrief of Lab 4.2*

- Nine weekly appends, one append with a new column, one compaction.
- January rows in the latest version have no channel: their files never had one.
- On a vacuumed copy, version 0 could no longer be read.

#### [day4#catalogues] A catalogue gives tables names, owners and permissions across engines

*Catalogues*

| Without a catalogue | With one |
| --- | --- |
| Readers need the folder's address | Readers ask for `finance.fct_order_line` |
| Each engine has its own permissions, or none | One place grants and revokes access |
| Nobody knows which tables exist | Tables are listed with owners and descriptions |

#### [day4#multi-engine] Any engine that reads the log reads the same snapshot

*One copy, several engines*

1. **Writer** The pipeline commits version *n*
2. **Log** Lists version *n*'s files
3. **Readers** SQL engine, data frames, a notebook: the same rows

#### [day4#mid-run-failure] A run that stops half-way leaves some outputs new and some old

*Failure in the middle*

The stock pipeline publishes week by week. A dropped connection after week 2 leaves week 1 new and weeks 2 and 3 from the night before. Readers see a mixture until something repairs it.

#### [day4#recover-by-rerun] When every step is idempotent, recovery is running it again

*Recovery*

- Sources rebuilt from the raw files, models rebuilt by dbt, each partition replaced whole.
- No cleanup script, no manual delete, no "which rows did the failed run write?"
- The run history keeps the failure on record beside the success.

#### [day4#prove-identity] Compare fingerprints of the recovered table and a clean run

*Proof, not belief*

```sql
-- file: sql
select count(*), sum(units),
       md5(string_agg(move_id || '|' || units, ',' order by move_id))
from stock_on_hand_weekly;
```

#### [day4#retry-or-rerun] A retry absorbs a passing fault inside the run; a re-run repairs after it

*Two tools*

Both rely on the same property. A retry is cheaper and invisible to readers; a re-run is what is left when retries ran out.

#### [day4#lab-4-3-brief] Break the pipeline, recover it, and read the result from a second engine

*Lab 4.3, the graded lab*

- Evidence: the run history, two equal fingerprints, and a run log without any path of your computer.
- Graded: your trainer marks the run and asks you to explain one step.

#### [day4#check-recovery] What proves the recovery worked?

*Checkpoint*

**Question:** The stock pipeline failed half-way last night and succeeded on a re-run this morning.

- A. The second run's status is SUCCESS
- B. The row count equals yesterday's
- C. The table's fingerprint equals a clean run's on the same inputs
- D. The table's last commit is after the failure

#### [day4#lab-4-3] Orchestrate, fail, retry and read from a second engine

Lab 4.3 · 45 min

Entry lab, graded: run the pipeline as assets, fail it mid-publish, recover by re-running, retry inside one run, and read the Delta snapshot from DuckDB through the log.

[D4_3.ipynb](https://sdaiaacademy.github.io/dev-dat-201/labs/D4_3.ipynb)

- [ ] Run once and take the table's fingerprint (8 min)
- [ ] Fail it while February is published; read the history (6 min)
- [ ] Re-run and prove the table equals the clean run (8 min)
- [ ] Absorb the same failure with a retry policy (5 min)
- [ ] Replay the Delta log; read a snapshot with DuckDB (14 min)
- [ ] Write the run log for the assessor (4 min)
- [ ] ✱ Stretch: Compact the table; the second engine still reads the same figures at both versions.

### Session 4: Erasure through history and snapshots

#### [day4#s4] Erasure through history and snapshots

*Session 4*

- Find every place a customer's data survives: history rows, served tables and snapshots
- Erase a customer so that time travel cannot bring them back
- Record the erasure without recording the personal data

#### [day4#debrief-4-3] Failure, re-run, retry: the same 10,915 rows every time

*Debrief of Lab 4.3*

- Runs: success, failure, success, success (the last with a retry inside it).
- DuckDB read the snapshot from the log, with the same fingerprint as the warehouse.

#### [day4#where-it-survives] History and snapshots keep a person's data in places a DELETE does not reach

*Built to remember*

- Type 2 history rows: every version of the record.
- Tables rebuilt from those rows: dimensions, facts, marts.
- Every table version that time travel can still read.
- The raw files the pipeline rebuilds from.

#### [day4#destruction] Destruction makes data unreadable and irretrievable, or the person unidentifiable

*What the law asks*

- PDPL Article 1 defines destruction in those terms.
- Article 4 gives the data subject the right to request destruction, in the cases it sets out.
- Articles 11 and 18 require destruction when the data is no longer needed for its purpose.

> **The company's own procedure.** How a request is carried out in a pipeline is the company's rule, approved by its data protection officer.

#### [day4#delete-then-vacuum] Delete makes a new version without the rows; vacuum removes the old files

*In a table format*

1. **Delete or unlink** New version: the person gone from it
2. **Time travel** Old versions still return them
3. **Vacuum** Old files deleted; old versions unreadable

#### [day4#erasure-record] Record the erasure without recording the person

*Proving it was done*

A request reference, the date, who approved and who carried it out, the places processed with row counts, the table versions removed, and what remains to do. No code, no pseudonym, no key.

#### [day4#check-erasure] Is the visitor erased?

*Checkpoint*

**Question:** A visitor asked for destruction. The team deleted their rows from the visits table (a Delta table) and from the visit-count mart. Nothing else was done.

- A. Yes: the latest versions hold no rows of theirs
- B. No: time travel still returns them until the old files are vacuumed
- C. No: every visit they made must also be removed from the counts
- D. Yes, once an erasure record is written

#### [day4#lab-4-4] Erase one customer everywhere

Lab 4.4 · 30 min

Addition to the entry's lab lines: a sole-trader customer asks for destruction of their data; remove them from history rows and served tables, vacuum the Delta table so no snapshot returns them, and write an erasure record that holds no personal data.

[D4_4.ipynb](https://sdaiaacademy.github.io/dev-dat-201/labs/D4_4.ipynb)

- [ ] List every table and snapshot that holds the customer (6 min)
- [ ] Delete from history rows and served tables (6 min)
- [ ] Unlink them in the Delta table; time travel still finds them (5 min)
- [ ] Vacuum and prove no version returns them (8 min)
- [ ] Write the erasure record (5 min)
- [ ] ✱ Stretch: Say what happens to the raw extracts, and draft the rule the data protection officer should approve.

#### [day4#debrief-4-4] Gone from every table and version, but not yet from the raw files or the log

*Debrief of Lab 4.4*

- The nightly rebuild from the raw customer file brought the customer back.
- Two log files still held a version key in their file statistics.
- Both belong in the procedure the data protection officer approves.

#### [day4#capstone-brief] A new quarter, your own pipeline, re-run by the assessor from a clean checkout

*Capstone*

- Starter data in `labs/capstone/`: a new quarter with its own planted problems.
- Any AI tool is allowed; you review and defend what it wrote.
- Submission: a public GitHub repository, one per participant.

- Defence: 5 minutes of talk, 5 of questions, with a live repair of a failure the assessor injects.
- The rubric is on the course page.

#### [day4#wrap-up] Three things to keep

*Day 4 · wrap-up*

- **Recover by re-running.** Idempotent steps turn failures into re-runs, proved by fingerprints.
- **Tables, not folders.** A log of commits gives versions, schemas and readers that agree.
- **History has a cost.** Erasure reaches history, snapshots and raw files, by procedure.

#### [day4#next] Capstone: the margin mart, re-run and defended

*Next*

Build it, run it twice, break it, defend it.
