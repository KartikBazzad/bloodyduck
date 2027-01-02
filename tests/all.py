#!/usr/bin/env python3
"""Runs every test, a few at a time, and says which failed. About a minute and a half on eight cores.

all.py [JOBS] [NAME ...]   JOBS is how many run side by side (default: 4)
"""
import concurrent.futures, os, pathlib, subprocess, sys, time
ROOT = pathlib.Path(__file__).resolve().parent.parent
PY = sys.executable
SUITES = {  # The longest first, so that none is left running alone at the end.
    "durability": [PY, "tests/durability.py"],
    "files": [PY, "tests/files.py", "150", "9000"],
    "low memory": [PY, "tests/limits.py"],
    "unit": ["env", "BLOOD_TEST_TIMEOUT_MS=300000", "blood", "test"],  # the longest takes 10 s here, and once took over 120 s on GitHub
    "transactions": [PY, "tests/transactions.py"],
    "server, answers 1": [PY, "tests/server.py", "answers", "0", "2"],
    "server, answers 2": [PY, "tests/server.py", "answers", "1", "2"],
    "server": [PY, "tests/server.py", "talk"],
    "server, crowd": [PY, "tests/server.py", "crowd", "8"],
    "server, odd": [PY, "tests/server.py", "odd", "300", "5"],
    "server, drivers": [PY, "tests/drivers.py"],
    "server, tools": [PY, "tests/server.py", "tools"],
    "keys": [PY, "tests/keys.py", "30", "1"],
    "rules": [PY, "tests/rules.py"],
    "rules, random": [PY, "tests/rules.py", "random", "150", "1"],
    "several programs": [PY, "tests/several.py", "20", "1"],
    "attach": [PY, "tests/attach.py"],
    "attach, random": [PY, "tests/attach.py", "random", "100", "1"],
    "attach, several programs": [PY, "tests/attach.py", "crowd", "20"],
    "random": [PY, "tests/fuzz.py", "250", "44"],
    "random, 300 KB": ["env", "MEMORY=300KB", PY, "tests/fuzz.py", "250", "41"],
    "random windows": [PY, "tests/fuzz.py", "150", "43", "windows"],
    "regex": [PY, "tests/regex.py", "900", "7"],
    "random sorts": [PY, "tests/fuzz.py", "150", "45", "sorts"],
    "random, wider": [PY, "tests/fuzz.py", "200", "46", "wider"],
    "random lists": [PY, "tests/fuzz.py", "250", "48", "lists"],
    "lists, 300 KB": ["env", "MEMORY=300KB", PY, "tests/fuzz.py", "150", "49", "lists"],
    "random long decimals": [PY, "tests/fuzz.py", "250", "61", "long"],
    "windows+long": [PY, "tests/fuzz.py", "150", "62", "windows+long"],
    "structs+long": [PY, "tests/fuzz.py", "150", "63", "structs+long"],
    "long decimals, 300 KB": ["env", "MEMORY=300KB", PY, "tests/fuzz.py", "150", "64", "wider+long"],
    "random structs": [PY, "tests/fuzz.py", "250", "50", "structs"],
    "structs, 300 KB": ["env", "MEMORY=300KB", PY, "tests/fuzz.py", "150", "51", "structs"],
    "wider, 300 KB": ["env", "MEMORY=300KB", PY, "tests/fuzz.py", "150", "47", "wider"],
    "random types": [PY, "tests/fuzz.py", "300", "71", "types"],
    "types, 300 KB": ["env", "MEMORY=300KB", PY, "tests/fuzz.py", "150", "72", "types"],
    "json files": [PY, "tests/json_files.py"],
    "random json": [PY, "tests/fuzz.py", "250", "52", "json"],
    "json, 300 KB": ["env", "MEMORY=300KB", PY, "tests/fuzz.py", "150", "53", "json"],
    "parquet": [PY, "tests/parquet.py"],
    "web files": [PY, "tests/remote.py"],
    "nested parquet": [PY, "tests/parquet_nested.py"],
    "partition": [PY, "tests/partition.py", "60", "700"],
    "sql": [PY, "tests/compare.py", "sql"],
    "stored": [PY, "tests/compare.py", "stored", *(f"tests/sql/{n}.sql" for n in ("grouping_many", "grouping", "aggregates", "joins", "decimal", "text", "dates", "blobs", "clocks", "intervals", "zones", "maps", "keys", "conflicts", "merge", "checks", "foreign_keys", "sequences", "schemas"))],
    "library": [PY, "tests/library.py", "c", "package", "values", "tables"],
    "library, sql": [PY, "tests/library.py", "sql"],
    "library, tables": [PY, "tests/library.py", "outside"],
    "extensions": [PY, "tests/extensions.py", "answers", "values", "tables", "broken"],
    "extensions, lives": [PY, "tests/extensions.py", "lives", "server", "library", "examples"],
    "shell": [PY, "tests/shell.py"],
    "tpch": [PY, "tests/compare.py", "tpch"],
    "docs": [PY, "tests/docs.py"],
    "site": [PY, "tests/site.py"],
}

def run(name):
    t = time.time()
    p = subprocess.run(SUITES[name], cwd=ROOT, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    lines = p.stdout.strip().splitlines() or [""]
    if p.returncode == 0: print(f"ok    {name:<16} {time.time() - t:5.1f} s   {lines[-1][:150]}", flush=True)
    else: print(f"FAIL  {name} (exit {p.returncode})\n" + "\n".join("      " + l[:600] for l in (lines if len(lines) <= 60 else lines[:20] + ["..."] + lines[-40:])), flush=True)
    return p.returncode == 0

args = sys.argv[1:]
jobs = int(args.pop(0)) if args and args[0].isdigit() else 4
built = list((ROOT / "bin").glob("libbloodyduck.*"))
names = args or [n for n in SUITES if (n != "tpch" or (ROOT / "data/tpch/tpch.bdb").exists()) and (n[:7] not in ("library", "several") and n not in ("attach", "attach, several programs") or built)]
if "tpch" not in names and not args: print("skipped: tpch, because bench/tpch_data.sh has not made the data")
if "library" not in names and not args: print("skipped: library, because tools/build-lib.sh has not built it")
with concurrent.futures.ThreadPoolExecutor(jobs) as pool: done = list(pool.map(run, names))
print(f"{sum(done)} of {len(done)} passed")
sys.exit(not all(done))
