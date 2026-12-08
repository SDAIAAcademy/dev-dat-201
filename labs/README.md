# Modern Data Engineering: labs

## Quick start

- Google Colab: open a notebook from the course page or the table below; its first cell clones this repository and installs `requirements-colab.txt`.
- Locally: clone the repository, then in `labs/` run `uv sync` and `uv run jupyter lab`. The packages are pinned in `uv.lock` (Python 3.12).
- The data is synthetic. The first cell of every lab generates it into `labs/data/` with a fixed seed (`prepare_data.py`, about 1.6 MB, about a second). Nothing is downloaded but the Python packages.

| Unit | Session | Notebook |
|---|---|---|
| Day 1 | Session 1 · Transactional and analytical systems, and ELT | [`D1_1.ipynb`](https://colab.research.google.com/github/SDAIAAcademy/dev-dat-201/blob/main/labs/D1_1.ipynb) |
| Day 1 | Session 2 · Raw, cleaned and served zones | [`D1_2.ipynb`](https://colab.research.google.com/github/SDAIAAcademy/dev-dat-201/blob/main/labs/D1_2.ipynb) |
| Day 1 | Session 3 · Window functions and incremental predicates | [`D1_3.ipynb`](https://colab.research.google.com/github/SDAIAAcademy/dev-dat-201/blob/main/labs/D1_3.ipynb) |
| Day 1 | Session 4 · Columnar files and partitioning | [`D1_4.ipynb`](https://colab.research.google.com/github/SDAIAAcademy/dev-dat-201/blob/main/labs/D1_4.ipynb) |
| Day 2 | Session 1 · Schema drift and idempotent loads | [`D2_1.ipynb`](https://colab.research.google.com/github/SDAIAAcademy/dev-dat-201/blob/main/labs/D2_1.ipynb) |
| Day 2 | Session 2 · Change data capture, merge and slowly changing dimensions | [`D2_2.ipynb`](https://colab.research.google.com/github/SDAIAAcademy/dev-dat-201/blob/main/labs/D2_2.ipynb) |
| Day 2 | Session 3 · Single node first, distributed when measured | [`D2_3.ipynb`](https://colab.research.google.com/github/SDAIAAcademy/dev-dat-201/blob/main/labs/D2_3.ipynb) |
| Day 2 | Session 4 · Classifying fields and dropping what is not needed | [`D2_4.ipynb`](https://colab.research.google.com/github/SDAIAAcademy/dev-dat-201/blob/main/labs/D2_4.ipynb) |
| Day 3 | Session 1 · Grain, facts and dimensions | [`D3_1.ipynb`](https://colab.research.google.com/github/SDAIAAcademy/dev-dat-201/blob/main/labs/D3_1.ipynb) |
| Day 3 | Session 2 · Tests, environments and state-aware builds | [`D3_2.ipynb`](https://colab.research.google.com/github/SDAIAAcademy/dev-dat-201/blob/main/labs/D3_2.ipynb) |
| Day 3 | Session 3 · Open contract standards | [`D3_3.ipynb`](https://colab.research.google.com/github/SDAIAAcademy/dev-dat-201/blob/main/labs/D3_3.ipynb) |
| Day 3 | Session 4 · Verifying agent-written transformations | [`D3_4.ipynb`](https://colab.research.google.com/github/SDAIAAcademy/dev-dat-201/blob/main/labs/D3_4.ipynb) |
| Day 4 | Session 1 · Retries, backfills and data-aware scheduling | [`D4_1.ipynb`](https://colab.research.google.com/github/SDAIAAcademy/dev-dat-201/blob/main/labs/D4_1.ipynb) |
| Day 4 | Session 2 · Snapshots, schema evolution, time travel and compaction | [`D4_2.ipynb`](https://colab.research.google.com/github/SDAIAAcademy/dev-dat-201/blob/main/labs/D4_2.ipynb) |
| Day 4 | Session 3 · Catalogues and multi-engine reads | [`D4_3.ipynb`](https://colab.research.google.com/github/SDAIAAcademy/dev-dat-201/blob/main/labs/D4_3.ipynb) |
| Day 4 | Session 4 · Erasure through history and snapshots | [`D4_4.ipynb`](https://colab.research.google.com/github/SDAIAAcademy/dev-dat-201/blob/main/labs/D4_4.ipynb) |

## On a laptop

```bash
cd labs
uv sync                  # first time only, a few minutes
uv run jupyter lab
```

On Windows, long paths can break the install or the dbt and Delta folders. Two environment variables move the long folders somewhere short, for example a folder `C:\dd201` that you create:

| Variable | What it moves |
|---|---|
| `UV_PROJECT_ENVIRONMENT` | The virtual environment uv creates (set it before `uv sync`) |
| `DD201_WORK` | The labs' work files: databases, Parquet, the Delta table, run storage |

In Windows PowerShell, from `labs/`, in the same window that then starts Jupyter:

```powershell
New-Item -ItemType Directory -Force C:\dd201 | Out-Null
$env:UV_PROJECT_ENVIRONMENT = "C:\dd201\venv"
$env:DD201_WORK = "C:\dd201\work"
uv sync
uv run jupyter lab
```

Other variables the labs read: `DD201_QUICK=1` runs Lab 2.3 at smaller sizes, for a slow machine.

## What is in this folder

| Path | What it is |
|---|---|
| `D*_*.ipynb` | The participant notebooks: exercises raise `NotImplementedError` until you write them; a safety net lets the rest of the notebook run |
| `solutions/` | The same notebooks with the reference code. Lab solutions are public |
| `checks.json` | Digests of the lab answers. A check prints `PASS key` or `not yet: key differs`, never the expected value. The digests are not secret (a small answer space can be found by trying every value); the solutions are public anyway |
| `prepare_data.py` | Generates the case data with a fixed seed |
| `mde.py` | Helpers shared by the labs: paths, checks, the local supplier API, dbt runner, pseudonyms |
| `ref.py` | The reference pipeline the later labs start from, so a lab never depends on finishing the one before |
| `mart/` | The dbt project for the margin mart (DuckDB adapter) |
| `pipeline.py` | The Dagster assets that run sources, the mart and the Delta publish |
| `_src/`, `_tools/` | The notebook sources and the tools that build them and compute every figure on the slides (`slide_figures.py`) |

The notebooks are generated from the percent-format sources in `labs/_src/` by `labs/_tools/py2nb.py` (`uv run python _tools/py2nb.py` from `labs/`), which also writes the solutions to `labs/solutions/`. Edit the sources, not the notebooks.

## Graded labs

Labs 1.3, 2.2, 3.2, 3.3 and 4.3 are the catalog entry's labs and carry the graded-lab weight. The published notebooks, solutions included, are the same notebooks that are graded: no variant sheet is written yet, so a participant could copy a public solution. Until variants exist, the trainer marks each graded run in class and asks the participant to explain one step of their own code; the course's authenticity rests on the supervised check, the capstone re-run and the live repair (see the course README).

## Timings

Every timing a lab prints depends on the machine. Lab 1.4 and Lab 2.3 record the machine beside their numbers; compare ratios on one machine, never seconds across machines.
