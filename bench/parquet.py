#!/usr/bin/env python3
"""TPC-H straight from Parquet files, best of N runs inside one process, then COPY in both directions.

The files come from DuckDB and are kept in data/tpch/parquet."""
import pathlib, re, subprocess, sys, tempfile, time
ROOT = pathlib.Path(__file__).resolve().parent.parent
N = int(sys.argv[1]) if len(sys.argv) > 1 else 3
DIR = ROOT / "data/tpch/parquet"
TABLES = "region nation supplier customer part partsupp orders lineitem".split()
OURS, THEIRS = [str(ROOT / "bin/bloodyduck")], ["duckdb", "-no-agent"]
if not DIR.exists():
    DIR.mkdir()
    for t in TABLES: subprocess.run([*THEIRS, "-readonly", str(ROOT / "data/tpch/tpch.duckdb"), "-c", f"copy {t} to '{DIR}/{t}.parquet'"], check=True)

def times(cmd, out):
    r = subprocess.run(cmd, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return [float(x) for x in re.findall(out, r.stdout + r.stderr)]
g, total = 1, [0, 0]
queries = sorted((ROOT / "bench/tpch").glob("q*.sql"))
for q in queries:
    sql = re.sub(r"((?:\bfrom|\bjoin|,)\s+)(" + "|".join(TABLES) + r")\b", rf"\1'{DIR}/\2.parquet'", q.read_text(), flags=re.I)
    a = min(times([*OURS, "-csv", "-timer"] + ["-c", sql] * N, r"Run Time: ([\d.]+) ms"))
    b = min(times([*THEIRS, "-csv", "-cmd", ".timer on"] + ["-c", sql] * N, r"Run Time \(s\): real ([\d.]+)")) * 1000
    g *= (a / b) ** (1 / len(queries)); total[0] += a; total[1] += b
    print(f"{q.stem}  {a:8.1f} ms   duckdb {b:8.1f} ms   {a / b:5.2f}x", flush=True)
print(f"total {total[0]:.0f} ms vs {total[1]:.0f} ms, geometric mean {g:.2f}x DuckDB's time")

with tempfile.TemporaryDirectory() as tmp:
    for what, sql in (("import lineitem", "create table t as from '{d}/lineitem.parquet'"), ("rewrite lineitem", "copy (from '{d}/lineitem.parquet') to '{t}/{n}.parquet'")):
        for name, cmd in (("bloodyduck", OURS), ("duckdb", THEIRS)):
            best = []
            for i in range(N):
                t0 = time.perf_counter()
                subprocess.run([*cmd, *([f"{tmp}/{name}{i}"] if "create" in sql else []), "-c", sql.format(d=DIR, t=tmp, n=name)], check=True, capture_output=True)
                best.append(time.perf_counter() - t0)
                pathlib.Path(f"{tmp}/{name}{i}").unlink(missing_ok=True)
            print(f"{what}, {name}: {min(best):.2f} s", flush=True)
    print(*[f"{n}: {pathlib.Path(f'{tmp}/{n}.parquet').stat().st_size / 1e6:.0f} MB" for n in ("bloodyduck", "duckdb")], sep=", ")
