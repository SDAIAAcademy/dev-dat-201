# /// script
# requires-python = ">=3.11"
# dependencies = ["duckdb>=2.0"]
# ///
"""Compute the numbers the slides show for parallel examples (never a lab's own answer).

    uv run python _tools/slide_figures.py      # from labs/

The parallel example is the trading company's stock movements at its warehouse: a synthetic table
built here with a fixed seed, different from every lab's data. Prints each figure with the slide
that uses it.
"""
import random
import shutil
import sys
from pathlib import Path

import duckdb

OUT = Path(__file__).resolve().parents[1] / "work" / "slide_figures"


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    rng = random.Random(2011)
    con = duckdb.connect()
    rows = [(f"MV-{i:06d}", f"2025-{rng.randrange(1, 13):02d}-{rng.randrange(1, 29):02d}", f"IT-{rng.randrange(1, 151):04d}",
             rng.choice(["in", "out", "count"]), rng.randrange(1, 60)) for i in range(60000)]
    con.sql("CREATE TABLE moves (move_id VARCHAR, moved_on DATE, item_code VARCHAR, kind VARCHAR, qty INTEGER)")
    con.executemany("INSERT INTO moves VALUES (?, ?, ?, ?, ?)", rows)
    con.sql(f"COPY (SELECT *, strftime(moved_on, '%Y-%m') AS month FROM moves) TO '{(OUT / 'by_month').as_posix()}' (FORMAT parquet, PARTITION_BY (month))")
    con.sql(f"COPY moves TO '{(OUT / 'moves.csv').as_posix()}' (HEADER)")
    con.sql(f"COPY moves TO '{(OUT / 'moves.parquet').as_posix()}' (FORMAT parquet)")
    text = con.sql(f"EXPLAIN ANALYZE SELECT sum(qty) FROM read_parquet('{(OUT / 'by_month').as_posix()}/*/*.parquet', hive_partitioning = true) WHERE month = '2025-06'").fetchall()[0][1]
    files = [l.strip(" │|") for l in text.splitlines() if "Scanning Files" in l]
    csv_mb = (OUT / "moves.csv").stat().st_size / 1e6
    pq_mb = (OUT / "moves.parquet").stat().st_size / 1e6
    print("day1 partition-pruning:", files[0] if files else "n/a")
    print(f"day1 row-vs-column: stock movements {len(rows)} rows, CSV {csv_mb:.2f} MB, Parquet {pq_mb:.2f} MB")
    con.close()
    shutil.rmtree(OUT)


if __name__ == "__main__":
    sys.exit(main())
