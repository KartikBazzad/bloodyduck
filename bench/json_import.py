#!/usr/bin/env python3
"""Times JSON files of three million objects: importing them into a new database file, and writing them. Best of 5,
process start to exit. It makes the files itself, which takes 1.5 GB in the folder for temporary files."""
import os, pathlib, subprocess, tempfile, time
DUCK, OURS = ["duckdb", "-no-agent"], [str(pathlib.Path(__file__).resolve().parent.parent / "bin/bloodyduck")]
ROWS = """select range id, 'name ' || range % 1000 as name, (range % 10000) * 1.25 as price, date '2024-01-01' + (range % 366)::int as day, range % 3 = 0 as ok,
  {'x': range, 'tags': ['a' || range % 10, 'b']} as info, case when range % 7 > 0 then 'some longer text with number ' || range end as note from range(3000000)"""

with tempfile.TemporaryDirectory() as t:
    subprocess.run([*DUCK, "-c", f"copy ({ROWS}) to '{t}/lines.json'; copy ({ROWS}) to '{t}/array.json' (array true); copy ({ROWS}) to '{t}/rows.parquet'"], check=True)
    for what, sql in (("import lines", f"create table o as from '{t}/lines.json'"), ("import array", f"create table o as from '{t}/array.json'"), ("write lines", f"copy (from '{t}/rows.parquet') to '{t}/out.json'")):
        for name, cmd in (("bloodyduck", OURS), ("duckdb", DUCK)):
            best = 9e9
            for i in range(5):
                t0 = time.perf_counter()
                subprocess.run([*cmd, f"{t}/new", "-c", sql], check=True, capture_output=True)
                best = min(best, time.perf_counter() - t0)
                os.remove(f"{t}/new")
            print(f"{what:<13} {name:<10} {best:.2f} s", flush=True)
    print(f"{os.path.getsize(f'{t}/lines.json') / 1e6:.0f} MB of lines")
