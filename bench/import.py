#!/usr/bin/env python3
"""Times importing the TPC-H orders CSV into a new database file: best of 5, process start to exit."""
import pathlib, subprocess, tempfile, time
ROOT = pathlib.Path(__file__).resolve().parent.parent
csv = ROOT / "data/tpch/orders.csv"
with tempfile.TemporaryDirectory() as t:
    for name, cmd in (("bloodyduck", [str(ROOT / "bin/bloodyduck")]), ("duckdb", ["duckdb", "-no-agent"])):
        best = []
        for i in range(5):
            t0 = time.perf_counter()
            subprocess.run([*cmd, f"{t}/{name}{i}", "-c", f"create table o as from '{csv}'"], check=True, capture_output=True)
            best.append(time.perf_counter() - t0)
        print(f"{name}: {min(best):.2f} s for {csv.stat().st_size / 1e6:.0f} MB, file {pathlib.Path(f'{t}/{name}0').stat().st_size / 1e6:.0f} MB")
