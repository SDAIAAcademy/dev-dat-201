---
course: "Modern Data Engineering"
code: "DEV-DAT-201"
version: "2027.1.0"
deck: "day2"
day: 2
language: "en"
view: "trainee"
source: "https://sdaiaacademy.github.io/dev-dat-201/slides/day2.html"
---

# Modern Data Engineering

## Day 2: Ingestion and change

Loads that can run twice and keep history

#### [day2#title] Ingestion and change

*SDAIA Academy · Modern Data Engineering*

Day 2: Loads that can run twice and keep history

AI Engineering Track · 4 teaching days + capstone day · 4 sessions · 4 labs · DEV-DAT-201

#### [day2#agenda] Ingestion and change

*Today*

- **Session 1 · Schema drift and idempotent loads**: A load that can run again without doubling anything, and a schema that may grow without warning
- **Session 2 · Change data capture, merge and slowly changing dimensions**: Watermarks, cursors and change feeds applied at most once, with type 2 history
- **Session 3 · Single node first, distributed when measured**: One machine handles more than most teams expect; measure before adding a cluster
- **Session 4 · Classifying fields and dropping what is not needed**: Every source field gets a classification and a reason to stay, or it does not reach the served layer

#### [day2#check-review-day1] Which predicate finds every changed row since the last load?

*Review of Day 1*

**Question:** The warehouse's stock counts are corrected days after they are taken. Last night's load stored the largest `updated_at` it saw. Tonight's load must pick up every new count and every correction.

- A. WHERE counted_on > the date of the last load
- B. WHERE updated_at > the stored watermark
- C. WHERE counted_on within the last seven days
- D. ROW_NUMBER over the count id, keep 1

### Session 1: Schema drift and idempotent loads

#### [day2#s1] Schema drift and idempotent loads

*Session 1*

- Design a file load whose re-run adds nothing
- Record load state: what was loaded, when, and with which content hash
- Absorb an added column by name without breaking earlier loads

#### [day2#it-will-run-twice] Every load will run twice one day

*The second run*

- **A retry.** The scheduler retries after a timeout that hid a success.
- **A restart.** The machine restarts in the middle of a run.
- **A backfill.** Someone reloads last month after a fix.
- **A re-delivery.** The source sends the same data again.

A load that doubles its rows on the second run turns every one of these into a wrong report.

#### [day2#idempotent] Running a load twice leaves the same result as running it once

*Idempotent loads*

- **Replace a slice.** Delete the month, insert the month, in one transaction.
- **Merge by key.** Update the rows whose key exists, insert the rest.
- **Skip by log.** Record what was loaded; load only what is not recorded.

#### [day2#load-log] A load log records each file by the hash of its content

*Skip by log*

| file_name | sha256 | rows | loaded_at |
| --- | --- | --- | --- |
| notes_week_01.csv | 9c1e… | 412 | day 8 |
| notes_week_02.csv | 47ab… | 398 | day 15 |
| notes_week_02 (copy).csv | 47ab… | 0 | skipped |

```python
# file: python · delivery notes, a parallel example
digest = sha256(path.read_bytes()).hexdigest()
if con.execute("SELECT 1 FROM load_log WHERE sha256 = ?",
               [digest]).fetchone():
    return 0                      # loaded before
insert_rows(path)
log(path.name, digest, rows)
```

#### [day2#hash-or-name] A name says where a file was put; a hash says what is in it

*What identifies a file?*

- The same content under two names: a hash skips the second.
- One name reused for new content: a hash loads it.
- The same rows with a new export time: a new hash. Only a key on the rows themselves catches it.

#### [day2#schema-drift] Sources change shape without asking

*Schema drift*

```sql
-- file: sql · delivery notes
-- week 9 adds vehicle_code
ALTER TABLE landing ADD COLUMN vehicle_code VARCHAR;

INSERT INTO landing BY NAME
SELECT *, 'notes_week_09.csv' AS source_file
FROM read_csv('notes_week_09.csv', all_varchar = true);
```

- **By position.** A new column in the middle shifts every value after it into the wrong column, often silently.
- **By name.** Each value lands in its own column; an unknown column is refused until someone adds it.

#### [day2#drift-policy] A drift policy says what the load does with each kind of change

*Decide before it happens*

| Change | Load does | Then |
| --- | --- | --- |
| Column added | Absorb by name | Classify the new field before it is served |
| Column removed | Stop and alert | Ask the owner: gone, or renamed? |
| Type changed | Load as text; quarantine what fails | Agree the type with the owner |
| Column renamed | Seen as removed plus added | Map it in the cleaned zone |

#### [day2#check-idempotent] Which load can run twice safely?

*Checkpoint*

**Question:** The delivery-note load runs nightly. Last night it inserted the rows, then crashed before writing its log row. Tonight it runs again.

- A. Insert the rows, then write the log row, as two statements
- B. Skip any file whose name is already in the landing table
- C. Write the log row first, then insert the rows
- D. Insert the rows and the log row in one transaction

#### [day2#lab-2-1] A file load that a re-run cannot double

Lab 2.1 · 30 min

Addition to the entry's lab lines: a load log keyed by content hash, a re-run that adds nothing, and a new column absorbed by name.

[D2_1.ipynb](https://sdaiaacademy.github.io/dev-dat-201/labs/D2_1.ipynb)

- [ ] Load one extract and log it (6 min)
- [ ] Skip files whose hash is already logged (8 min)
- [ ] Re-run the whole load and compare counts (6 min)
- [ ] Absorb the new column by name, not by position (7 min)
- [ ] Explain why the re-sent copy passes the hash check, and what removes its lines (3 min)
- [ ] ✱ Stretch: Load each file and its log row in one transaction, and show that a failure in the middle leaves neither.

### Session 2: Change data capture, merge and slowly changing dimensions

#### [day2#s2] Change data capture, merge and slowly changing dimensions

*Session 2*

- Page through an API with a cursor and a stored watermark
- Apply a change feed in log order, at most once, deletes included
- Keep type 2 history with validity ranges and a current flag

#### [day2#capture-change] Three ways to learn what changed in a source

*Change data capture*

- **Compare snapshots.** Copy everything, diff with yesterday. Simple, expensive, misses changes between copies.
- **Query by change time.** Ask for rows changed since a watermark. Needs a reliable change time; misses deletes and in-between versions.
- **Read a change feed.** Every insert, update and delete in commit order. Complete, but each event must be applied once.

#### [day2#watermark-cursor] The watermark says where the last load ended; the cursor says where this page ends

*An incremental API*

```python
# file: python · a carrier's delivery-status API, a parallel example
since, cursor, rows = load_state("carrier_api"), None, []
while True:
    body = get(f"/deliveries?updated_since={since}" + (f"&cursor={cursor}" if cursor else ""))
    rows += body["data"]
    cursor = body["next_cursor"]
    if not cursor:
        break
merge(rows)                                         # first the data ...
save_state("carrier_api", max((r["updated_at"] for r in rows), default=since))  # ... then the watermark
```

#### [day2#merge] Compare each incoming row with the current version, and act only on a difference

*Merge by key*

1. **Hash** the tracked fields of each incoming row
2. **Join** to the current version by key
3. **Same hash** nothing to do
4. **New or different** close and insert

Fetching the same rows twice then changes nothing: the second time every hash matches.

#### [day2#scd-types] Type 1 overwrites; type 2 keeps every version with its validity

*Slowly changing dimensions*

| item | storage_zone | valid_from | valid_to | is_current |
| --- | --- | --- | --- | --- |
| IT-0042 | Z-cold | 2000-01-01 | day 40 | false |
| IT-0042 | Z-dry | day 40 | NULL | true |

- A fact joins to the version valid on its own date: `d >= valid_from AND d < coalesce(valid_to, '9999-12-31')`, closed at the start and open at the end, so the change day matches one version only.
- The first version you ever saw is assumed valid from the start, and the notes say so.

#### [day2#feed-once] In log order, at most once, deletes included

*Applying a change feed*

- **Log order:** sort by the sequence number, never by arrival.
- **At most once:** store the last sequence number applied; skip anything at or below it, and any event delivered twice.
- **Deletes:** close the current version and open none. History stays, because old facts still need it.

#### [day2#lab-2-2-brief] Two incremental loads, then the same loads again

*Lab 2.2, the graded lab*

- The supplier API runs on your own machine; set its clock to each month end and load.
- The proof is the second run: zero changes and identical history.
- Graded: your trainer marks the run; checks say PASS or "not yet", never the value.

#### [day2#check-scd] What does the second run do?

*Checkpoint*

**Question:** The storage-zone load fetched the same twenty items twice because a retry fired after a timeout. Each item's zone is unchanged since the first fetch. What should the second merge do?

- A. Nothing: every incoming hash equals the current version's
- B. Close the twenty current versions and open twenty new ones
- C. Overwrite the twenty rows in place
- D. Stop with an error, because the rows were already loaded

#### [day2#lab-2-2] Incremental API and change-feed loads with history

Lab 2.2 · 45 min

Entry lab, graded: the supplier API loaded with a cursor and a watermark, the cost change feed applied as type 2 history, then every load repeated with nothing changed.

[D2_2.ipynb](https://sdaiaacademy.github.io/dev-dat-201/labs/D2_2.ipynb)

- [ ] Page through the API and store the watermark (9 min)
- [ ] Merge suppliers as type 2 history (9 min)
- [ ] Apply the cost feed in log order, once (10 min)
- [ ] Repeat every load and compare counts and history (8 min)
- [ ] Write the run log (5 min)
- [ ] Find what the monthly API loads could not see (4 min)
- [ ] ✱ Stretch: Handle the rate limit the API returns on one request with a wait and a retry, and log it.

### Session 3: Single node first, distributed when measured

#### [day2#s3] Single node first, distributed when measured

*Session 3*

- Estimate whether a workload fits one machine from its size and growth
- Measure run time of one query on two single-node engines at growing sizes
- State the evidence that would justify a distributed engine

#### [day2#debrief-2-2] Three month-end loads kept 38 supplier versions and missed five

*Debrief of Lab 2.2*

- **38 / 30** supplier versions / current
- **205 / 164** cost versions / current
- **0** changes on the second run

- Four suppliers changed before the first load ever ran: their December versions were never seen.
- One supplier changed twice in February; a month-end load sees only the last change.
- The cost feed missed nothing: a feed carries every change, a "changed since" API only the latest.

#### [day2#how-big] Most analytical data fits on one machine

*How big is big?*

| Data | Rough size | One machine? |
| --- | --- | --- |
| This quarter's order lines | About 11 thousand rows, under 1 MB as Parquet | Trivially |
| Ten years of a mid-sized distributor | Tens of millions of rows, a few GB | Yes, in seconds |
| Every click of a national app | Billions of rows a day, many TB | Measure: probably not |

#### [day2#single-node-engines] Columnar, vectorised and able to spill to disk

*Single-node engines*

- **DuckDB.** An in-process SQL database: no server, reads Parquet and CSV in place, spills larger-than-memory work to disk.
- **Polars.** A data frame library with a lazy query planner: the same kind of plan, written as Python expressions.

#### [day2#what-a-cluster-costs] A cluster adds capacity, and also network, coordination and operations

*Distributed engines*

- **What it adds.**
  - Data larger than one machine's disks
  - Work split across many machines
  - Many heavy users at once
- **What it costs.**
  - Data shuffled over the network
  - Start-up and scheduling time on every job
  - A platform to run, secure and pay for

#### [day2#evidence-for-scale] Move to a distributed engine on evidence, not on fashion

*When to move*

- The data, even compressed and spilled, does not fit one machine.
- The run misses its deadline after the query and the layout are tuned.
- Concurrent users queue behind each other on one machine.

#### [day2#measure-honestly] Grow the input, keep the machine, record both

*Measuring*

- Scale the same data by copies with distinct keys, so the engine cannot shortcut duplicates.
- Check that both engines give the same answer before timing them.
- Best of three, machine noted, ratios compared.

#### [day2#check-scale] What should the team do?

*Checkpoint*

**Question:** The stock-movement history is 40 million rows, 2 GB as Parquet, growing 10% a year. The nightly aggregation takes four minutes on one machine and must finish within an hour. A vendor proposes a cluster.

- A. Adopt the cluster now, before the data grows
- B. Rewrite the job for a cluster to make it faster
- C. Stay on one machine and record the size and run time to watch
- D. Keep only the last year of movements

#### [day2#lab-2-3] Measure two engines at three sizes

Lab 2.3 · 30 min

Addition to the entry's lab lines: run the margin aggregation on DuckDB and Polars at one, four and sixteen times the quarter's lines, record the times with the machine noted, and write when a distributed engine would pay off.

[D2_3.ipynb](https://sdaiaacademy.github.io/dev-dat-201/labs/D2_3.ipynb)

- [ ] Build the scaled inputs (5 min)
- [ ] Time the aggregation on DuckDB at each size (8 min)
- [ ] Time it on Polars at each size (7 min)
- [ ] Tabulate time against rows (5 min)
- [ ] Write the threshold you would watch, with your machine noted (5 min)
- [ ] ✱ Stretch: Repeat the largest size with a low memory limit for DuckDB and see whether it spills to disk or fails.

### Session 4: Classifying fields and dropping what is not needed

#### [day2#s4] Classifying fields and dropping what is not needed

*Session 4*

- Classify every source field and record why
- Drop or pseudonymise personal fields the margin report does not need
- Test that no contact field reaches the served layer

#### [day2#why-classify] Loading first means you hold data you never asked for

*ELT keeps everything*

- The raw zone keeps every field a source sends, including ones nobody needs.
- A field that arrives without warning (Session 1's drift) may be personal data.
- The PDPL limits collected personal data to the minimum necessary for the purpose (Article 11(3)).

#### [day2#classification-levels] Four levels by the harm disclosure would do

*A classification scheme*

| Level | Example in the warehouse's visitor log |
| --- | --- |
| Top Secret | None here |
| Secret | The visitor's phone number |
| Restricted | Visit times, purpose of visit |
| Public | The warehouse's opening hours |

> **Whose scheme?** The national Data Classification Policy defines these four levels for public entities. The trading company is private: the course uses them as the company's own rule, modelled on the national levels.

#### [day2#personal-or-not] Does the field identify a person, directly or indirectly?

*The second question*

- **Personal.** A visitor's name or phone; a code that points to one visitor's record; a sole trader's business details.
- **Not personal.** A company's code; a count of visits per day; the warehouse's opening hours.

#### [day2#keep-pseudonymise-drop] Keep, pseudonymise or drop, and write down why

*One action per field*

| Visitor log field | Needed for visits per day? | Action |
| --- | --- | --- |
| visit_time | Yes | Keep |
| visitor_id | Only to count repeat visits | Pseudonymise |
| phone, name | No | Drop before the cleaned zone |

#### [day2#keyed-pseudonym] Use a keyed hash, and keep the key out of the repository

*Pseudonyms*

```python
# file: python · visitor ids
import hmac, hashlib
def pseudonym(visitor_id: str, key: bytes) -> str:
    return "VK-" + hmac.new(key, visitor_id.encode(), hashlib.sha256).hexdigest()[:16]
```

- The same id always gives the same pseudonym, so joins still work.
- Without the key, nobody can recompute it from a list of possible ids.

#### [day2#pseudonymous-not-anonymous] Pseudonymised data is still personal data

*A common mistake*

Whoever holds the key, or enough other fields, can link a pseudonym back to a person. Pseudonymisation lowers the risk; it does not remove the obligations. The served table still has a classification, an owner and a test.

#### [day2#check-classify] What should happen to this field?

*Checkpoint*

**Question:** The visitor log gains a field, `emergency_contact_phone`. The report built on it counts visits per day and per visiting company.

- A. Keep it in the served table in case it is useful later
- B. Drop it before the served layer and record the decision
- C. Pseudonymise it and keep it in the served table
- D. Keep it but hide the column in the dashboard

#### [day2#lab-2-4] Classify every field, keep only what the report needs

Lab 2.4 · 30 min

Addition to the entry's lab lines: a classification register, a keyed pseudonym for the customer code, no contact field served, and a test that proves it.

[D2_4.ipynb](https://sdaiaacademy.github.io/dev-dat-201/labs/D2_4.ipynb)

- [ ] List every source field with the system it comes from (5 min)
- [ ] Classify each field and mark whether the margin report needs it (8 min)
- [ ] Pseudonymise the customer code with a keyed hash (6 min)
- [ ] Build the served customer table without contact fields (6 min)
- [ ] Test the served layer for contact data (5 min)
- [ ] ✱ Stretch: Show why an unkeyed hash of the customer code protects nothing: reverse it for all 400 codes.

#### [day2#wrap-up] Three things to keep

*Day 2 · wrap-up*

- **Twice is the test.** A load is finished when running it again changes nothing.
- **History on purpose.** Type 2 with validity ranges, and a note on what a source could not tell you.
- **Minimum necessary.** Every field classified; only what the report needs is served.

#### [day2#next] Day 3: Modelling, transformation and contracts

*Next*

A star schema built as tested dbt models, a contract with the finance lead, and a review of SQL an agent wrote.
