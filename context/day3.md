---
course: "Modern Data Engineering"
code: "DEV-DAT-201"
version: "2027.1.0"
deck: "day3"
day: 3
language: "en"
view: "trainee"
source: "https://sdaiaacademy.github.io/dev-dat-201/slides/day3.html"
---

# Modern Data Engineering

## Day 3: Modelling, transformation and contracts

A star schema as tested code, held to a contract

#### [day3#title] Modelling, transformation and contracts

*SDAIA Academy · Modern Data Engineering*

Day 3: A star schema as tested code, held to a contract

AI Engineering Track · 4 teaching days + capstone day · 4 sessions · 4 labs · DEV-DAT-201

#### [day3#agenda] Modelling, transformation and contracts

*Today*

- **Session 1 · Grain, facts and dimensions**: One sentence of grain decides every join; a reconciliation catches the join that breaks it
- **Session 2 · Tests, environments and state-aware builds**: Models as version-controlled SQL, tests that stop a build, two targets, and rebuilding only what changed
- **Session 3 · Open contract standards**: A contract written in an open standard, with classification, compiled into checks the build cannot skip
- **Session 4 · Verifying agent-written transformations**: Generated SQL is reviewed like any other: against the grain, the tests and a reconciliation

#### [day3#check-review-day2] Which validity range is right?

*Review of Day 2*

**Question:** An item moved from the cold zone to the dry zone on day 40. The storage-zone history is type 2. Which pair of rows records it correctly?

- A. Cold valid until day 40, not current; dry valid from day 40, current
- B. One row, dry, valid from the first day, current
- C. Cold valid from the first day, current; dry valid from day 40, current
- D. Cold valid until the day the load ran; dry valid from that day

### Session 1: Grain, facts and dimensions

#### [day3#s1] Grain, facts and dimensions

*Session 1*

- Declare the grain of a fact table in one sentence
- Join each fact row to the dimension version valid on its date
- Detect a fan-out join by reconciling counts and sums

#### [day3#grain-first] Declare the grain: what one row of the fact stands for

*Before any SQL*

- **A grain sentence.** "One row per stock movement, as last corrected, with the item's storage zone on the day it moved."
- **Its key.** The columns whose values identify exactly one row: here `move_id`. A test will hold you to it.

Every later question (which join, which date, which version) is answered by the grain sentence.

#### [day3#star-schema] A fact table of events, surrounded by the things that describe them

*Facts and dimensions*

1. **dim_item** category, unit
2. **fct_stock_movement** one row per movement: qty, value
3. **dim_zone** versions over time

- **Facts** are events with numbers you add up.
- **Dimensions** are the things you filter and group by, kept with their history.
- A dimension date table lets every report use the same months and weekdays.

#### [day3#version-keys] A fact row points to the dimension version valid on its own date

*Joining to history*

```sql
-- file: sql · stock movements
select m.move_id, m.moved_on, z.zone_sk, m.qty
from movements m
left join dim_zone z
  on z.item_code = m.item_code
 and m.moved_on >= z.valid_from and m.moved_on < z.valid_to   -- one version only
```

- The surrogate key (`zone_sk`) names the version, not the item.
- Half-open ranges (from inclusive, to exclusive) never match two versions on the change day.

#### [day3#fan-out] A join that matches more than one row multiplies the fact

*The silent multiplier*

| move_id | item | zone rows matched | qty counted |
| --- | --- | --- | --- |
| MV-0101 | IT-0042 | 1 | 12 |
| MV-0102 | IT-0077 | 2 (item stored in two zones) | 2 × 8 |

- No error, no warning: the totals are simply larger.
- The causes: a key that is not unique on the other side, a missing date condition, two current versions.

#### [day3#reconcile] Reconcile rows, distinct keys and a sum, before and after every join

*Proving the grain held*

```sql
-- file: sql
select count(*), count(distinct move_id), sum(qty) from movements;
select count(*), count(distinct move_id), sum(qty) from fct_stock_movement;
-- all three equal, or a join changed the grain
```

#### [day3#additive] Store what adds up; compute ratios from the sums

*Measures*

| Measure | Add across rows? | So |
| --- | --- | --- |
| Quantity, value, cost | Yes | Store per row |
| Stock on hand | Across items, not across days | Take the last day of the period |
| Margin percent | Never | sum(margin) / sum(revenue) at the level asked |

#### [day3#check-grain] What does the reconciliation tell you?

*Checkpoint*

**Question:** Before the zone join: 60,000 rows, 60,000 distinct move ids, 1.2 million units. After it: 60,410 rows, 60,000 distinct move ids, 1.21 million units.

- A. The join dropped 410 movements
- B. The join added 410 new movements
- C. Some movements matched two zone rows; the join fanned out
- D. The difference is rounding in the units

#### [day3#lab-3-1] Declare the grain and catch a fan-out

Lab 3.1 · 25 min

Addition to the entry's lab lines: the margin fact's grain, a naive cost join caught by a reconciliation, and the fix: the primary supplier's cost valid on the order date.

[D3_1.ipynb](https://sdaiaacademy.github.io/dev-dat-201/labs/D3_1.ipynb)

- [ ] Write the grain and the columns that identify a row (4 min)
- [ ] Join lines to every supplier cost and reconcile counts (6 min)
- [ ] Fix the join with the primary supplier and the order date (9 min)
- [ ] Compare the margin from today's price list with the dated cost (6 min)
- [ ] ✱ Stretch: Find the item that gained a second supplier in March and show what the naive join does to that month.

### Session 2: Tests, environments and state-aware builds

#### [day3#s2] Tests, environments and state-aware builds

*Session 2*

- Build models as version-controlled SQL with tests and documentation
- Run one project against a development and a production target
- Rebuild only what changed with a state-aware selection

#### [day3#debrief-3-1] The naive join added 962 rows; today's price list understated every month

*Debrief of Lab 3.1*

| Month | Margin, today's cost | Margin, dated cost |
| --- | --- | --- |
| January | 5,698,126.18 | 5,784,120.22 |
| February | 5,312,248.19 | 5,367,583.00 |
| March | 6,060,042.17 | 6,090,187.58 |

#### [day3#dbt-models] A dbt model is a SELECT in a file; ref() draws the graph

*Transformations as code*

```sql
-- file: models/marts/fct_stock_movement.sql
select m.move_id, m.moved_on, z.zone_sk,
       m.qty, m.qty * i.unit_value as value
from {{ ref('stg_movements') }} m
join {{ ref('stg_items') }} i using (item_code)
left join {{ ref('dim_zone') }} z
  on z.item_code = m.item_code
 and m.moved_on >= z.valid_from
 and m.moved_on < z.valid_to
```

- dbt wraps the SELECT in the CREATE statement for you.
- `ref()` names the model it reads, so dbt knows the order to build in.
- The project is a folder of files in git: reviewed, versioned, rebuilt.

#### [day3#dbt-tests] Generic tests on columns, singular tests for anything else

*Tests in the build*

```yaml
# file: models/marts/_marts.yml
models:
  - name: fct_stock_movement
    columns:
      - name: move_id
        data_tests: [unique, not_null]
      - name: zone_sk
        data_tests:
          - relationships:
              arguments:
                to: ref('dim_zone')
                field: zone_sk
```

```sql
-- file: tests/assert_no_units_lost.sql
-- returns a row only when something is wrong
select 'units differ'
from (select sum(qty) q
      from {{ ref('fct_stock_movement') }}) f,
     (select sum(qty) q
      from {{ ref('stg_movements') }}) s
where f.q <> s.q
```

#### [day3#docs-lineage] Descriptions live beside the model; lineage comes from ref()

*Documentation from the code*

- `dbt docs generate` writes the manifest (models, tests, descriptions, the graph) and the catalogue (the built columns and types).
- The lineage of a column on Day 1 was traced by hand; here it is read from the manifest.
- A description that is not in the repository is not documentation.

#### [day3#environments] One project, two targets: build where it is safe to fail

*Development and production*

```yaml
# file: profiles.yml
mart:
  target: dev
  outputs:
    dev:  {type: duckdb, path: "{{ env_var('DD201_DB') }}", schema: dev}
    prod: {type: duckdb, path: "{{ env_var('DD201_DB') }}", schema: prod}
```

#### [day3#state-modified] Compare with production's manifest; build only what changed and what depends on it

*State-aware builds*

```bash
# file: terminal
dbt build --target prod --select state:modified+ --state prod_manifest/
```

- `state:modified`: the models whose code or configuration differs from the saved manifest.
- `+` after it: everything downstream, with their tests.

#### [day3#lab-3-2-brief] The fact, the mart and the tests that keep them honest

*Lab 3.2, the graded lab*

- Staging and dimensions are given; the fact, the mart and their tests are yours.
- Green in development before production.
- Graded: your trainer marks the run and asks you to explain one step.

#### [day3#check-dbt] Which test catches this?

*Checkpoint*

**Question:** A change to the stock-movement fact joins the zone table without the date condition. Every move id is still present once per zone version, and no column is NULL.

- A. relationships from zone_sk to dim_zone
- B. unique on move_id
- C. not_null on zone_sk
- D. a test that staging quantities are positive

#### [day3#lab-3-2] Star schema as tested transformations

Lab 3.2 · 45 min

Entry lab, graded: the fact and the monthly mart as dbt models over the supplied staging and dimensions, with tests, built in development and production, and their lineage.

[D3_2.ipynb](https://sdaiaacademy.github.io/dev-dat-201/labs/D3_2.ipynb)

- [ ] Read the staging models and the dimensions (5 min)
- [ ] Write fct_order_line at the declared grain (12 min)
- [ ] Write mart_margin_monthly for the finance lead (6 min)
- [ ] Add column tests and a reconciliation test (9 min)
- [ ] Build in development, then production, then only what changed (8 min)
- [ ] Generate documentation and list the fact's lineage (5 min)
- [ ] ✱ Stretch: Warn when a month's margin moves by more than 5 percent between two builds, and say why a warning and not a failure.

### Session 3: Open contract standards

#### [day3#s3] Open contract standards

*Session 3*

- Write a data contract in the Open Data Contract Standard
- Record field classification in the contract
- Compile the contract into checks that stop the build

#### [day3#debrief-3-2] 10,915 lines, every test green, and one model rebuilt for one change

*Debrief of Lab 3.2*

- **10,915** rows in the fact, one per order line
- **18,269,236.16** margin, all statuses, dated cost
- **1** model rebuilt by state:modified+

#### [day3#why-contracts] A contract says what a table promises, so a change cannot break a reader by surprise

*An agreement between two teams*

- **The producer.** Builds the table. Wants to change it freely.
- **The consumer.** Reads the table every month. Needs columns, types and meaning to stay put.

Written in a standard format, the agreement can be checked by a machine in every build, before anything ships.

#### [day3#odcs] The Open Data Contract Standard writes the agreement as YAML

*An open standard*

```yaml
# file: contracts/stock_on_hand_daily.odcs.yaml · a parallel example
apiVersion: v3.2.0
kind: DataContract
id: warehouse-stock-on-hand-daily
version: 1.0.0
status: active
schema:
  - name: stock_on_hand_daily
    properties:
      - {name: stock_date, logicalType: date, physicalType: DATE,
         required: true, primaryKey: true, primaryKeyPosition: 1, classification: restricted}
      - {name: item_code, logicalType: string, physicalType: VARCHAR,
         required: true, primaryKey: true, primaryKeyPosition: 2, classification: restricted}
      - {name: units, logicalType: integer, physicalType: INTEGER, required: true, classification: restricted}
```

#### [day3#schema-keys] Name, type, required, key: each line becomes a check

*What each property promises*

| In the contract | Checked in the build as |
| --- | --- |
| name and physicalType | The column exists with that type |
| required: true | not_null |
| primaryKey on two properties | The pair is unique |
| classification | Copied into the documentation for readers and reviewers |

#### [day3#quality-rules] Quality rules: a metric or a query, and a comparison

*Beyond the schema*

```yaml
# file: the same contract, quality section
    quality:
      - type: library
        metric: rowCount
        mustBeGreaterThan: 0
      - type: sql
        query: SELECT count(*) FROM ${object} WHERE units < 0
        mustBe: 0
```

#### [day3#classification-in-contract] Each property carries its classification

*Day 2's register, carried forward*

The register said how a field must be handled; the contract puts that beside the field, where every reader of the table sees it. A property that names a person cannot slip into a served table without someone writing its classification down.

#### [day3#breaking-or-not] Adding is compatible; renaming, retyping and removing break readers

*Changes*

| Change | Effect on a reader | Contract version |
| --- | --- | --- |
| Add a column | None | Minor: 1.0.0 to 1.1.0 |
| Rename a column | The old name is gone | Major: 2.0.0, both served for a while |
| Change a type | Comparisons and sums break | Major |

#### [day3#check-contract] What should the build do?

*Checkpoint*

**Question:** The stock-on-hand contract promises `units` as INTEGER. A change makes it DECIMAL(12,3) to allow part-units, and adds a column `unit_of_measure`.

- A. Fail, because a column was added
- B. Pass, because no column was removed
- C. Pass, and tell the readers afterwards
- D. Fail on the type of units, and pass the added column

#### [day3#lab-3-3] Write a contract and break it on purpose

Lab 3.3 · 40 min

Entry lab, graded: turn the finance lead's requirements into an ODCS contract for the monthly margin mart, compile it into tests that run in the build, then apply a seeded breaking change and watch the build fail.

[D3_3.ipynb](https://sdaiaacademy.github.io/dev-dat-201/labs/D3_3.ipynb)

- [ ] Read the finance lead's requirements (4 min)
- [ ] Write the contract: schema, types, keys and classification (12 min)
- [ ] Add two quality rules (6 min)
- [ ] Compile the contract to tests and build green (6 min)
- [ ] Apply the seeded breaking change and read the failure (8 min)
- [ ] Write what the producer must do instead (4 min)
- [ ] ✱ Stretch: Make a compatible change, an added column, and show that the contract still passes.

### Session 4: Verifying agent-written transformations

#### [day3#s4] Verifying agent-written transformations

*Session 4*

- Review a generated model against the grain, the tests and a reconciliation
- Find a defect that passes the tests and write the missing test
- Decide to accept, fix or reject, and record why

#### [day3#debrief-3-3] The producer's change failed in the producer's own build

*Debrief of Lab 3.3*

| Promised | Built after the change |
| --- | --- |
| month VARCHAR | month DATE |
| net_revenue DECIMAL(38,2) | missing (renamed to revenue) |

The added column of the compatible change passed the same contract.

#### [day3#agents-write-sql] An agent writes plausible SQL fast; plausible is not the same as right

*Agent-written transformations*

- It optimises for code that runs and tests that pass.
- It does not know your grain, your history rules or what finance reads.
- Its summary of its own change is a claim, not evidence.

#### [day3#review-gates] Four gates for any change, whoever wrote it

*The review*

1. **Read** Diff it against the model it replaces, join by join
2. **Test** Build with every existing test
3. **Reconcile** Against the reference: rows, keys, sums
4. **Add a test** For what the others missed

#### [day3#what-tests-miss] Tests check what someone thought of; a defect lives where nobody did

*Blind spots*

| Defect in a stock fact | Caught by |
| --- | --- |
| Zone join without a date | unique on move_id |
| Today's unit value for every movement | A reconciliation of value against the reference |
| Movement month taken from the correction date | Neither, until someone writes the test |

#### [day3#one-row-per-key] Remove the duplicates first, then compare the sums

*Reconciling a broken model*

A fan-out inflates every sum and hides any second defect inside the same numbers. Compare on one row per key and each difference has one cause.

#### [day3#decide-record] Accept, fix or reject, with the evidence, and keep the new test

*The outcome*

- **Accept.** Every gate passed, and you can say why each change is right.
- **Fix.** Small defects: fix them, say what you changed, rerun the gates.
- **Reject.** The change alters what a row means: send it back with the evidence.

#### [day3#check-review] Is the agent's claim enough?

*Checkpoint*

**Question:** An agent rewrote the stock fact and reports: "all 14 tests pass; totals unchanged". You confirm both. The finance team reads the fact by week.

- A. Not yet: reconcile by week and read the diff for date logic
- B. Accept: the tests and the totals are the evidence
- C. Reject: agent-written code is not allowed in the fact
- D. Ask the agent to write more tests and accept if they pass

#### [day3#lab-3-4] Review an agent-written model

Lab 3.4 · 25 min

Addition to the entry's lab lines, AI-tutor: a coding agent proposed a new version of the margin fact; build it against the tests and a reconciliation, find its three defects, write the test that would have caught the hidden one, and decide.

[D3_4.ipynb](https://sdaiaacademy.github.io/dev-dat-201/labs/D3_4.ipynb)

- [ ] Read the agent's model and its claim (4 min)
- [ ] Build it with the existing tests (5 min)
- [ ] Reconcile it against the reference fact (6 min)
- [ ] Write the missing test (6 min)
- [ ] Write the review decision (4 min)
- [ ] ✱ Stretch: Ask an assistant to fix the model, then put its fix through the same review.

#### [day3#wrap-up] Three things to keep

*Day 3 · wrap-up*

- **Grain first.** One sentence, one key, and a reconciliation after every join.
- **Promises in the build.** Tests and a contract that fail before a reader is surprised.
- **Review by evidence.** Read, test, reconcile, add a test: for agents and colleagues alike.

#### [day3#next] Day 4: Orchestration and table formats

*Next*

The pipeline as assets that recover by re-running, the mart as a Delta table read by a second engine, and one customer erased everywhere.
