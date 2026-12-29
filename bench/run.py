#!/usr/bin/env python3
"""Times each TPC-H query in both databases: best of N runs inside one process, data on disk. The databases
take turns three times, so that whatever else the computer does hits both."""
import json, pathlib, re, subprocess, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent
N = int(sys.argv[1]) if len(sys.argv) > 1 else 5
def times(cmd, out): 
    r = subprocess.run(cmd, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return [float(x) for x in re.findall(out, r.stdout + r.stderr)]
res = []
for q in sorted((ROOT / "bench/tpch").glob("q*.sql")):
    sql = q.read_text()
    a, b = [], []
    for _ in range(3):
        a += times([str(ROOT/"bin/bloodyduck"), str(ROOT/"data/tpch/tpch.bdb"), "-csv", "-timer"] + ["-c", sql] * N, r"Run Time: ([\d.]+) ms")
        b += [x * 1000 for x in times(["duckdb", "-no-agent", "-csv", str(ROOT/"data/tpch/tpch.duckdb"), "-cmd", ".timer on"] + ["-c", sql] * N, r"Run Time \(s\): real ([\d.]+)")]
    assert len(a) == N * 3 and len(b) == N * 3, (q, a, b)
    res.append({"query": q.stem, "bloodyduck_ms": min(a), "duckdb_ms": min(b), "bloodyduck_first_ms": a[0], "duckdb_first_ms": b[0]})
    print(f"{q.stem}  {min(a):8.1f} ms   duckdb {min(b):8.1f} ms   {min(a)/min(b):5.2f}x", flush=True)
g = 1
for r in res: g *= (r["bloodyduck_ms"] / r["duckdb_ms"]) ** (1 / len(res))
print(f"total {sum(r['bloodyduck_ms'] for r in res):.0f} ms vs {sum(r['duckdb_ms'] for r in res):.0f} ms, geometric mean {g:.2f}x DuckDB's time")
(ROOT / "bench/results.json").write_text(json.dumps(res, indent=1))
