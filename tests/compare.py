#!/usr/bin/env python3
"""Runs the same SQL in BloodyDuck and DuckDB and compares the results.

compare.py tpch            the 22 TPC-H queries (needs bench/tpch_data.sh first)
compare.py sql FILE...     files of statements; each `-- check` starts a new query
compare.py stored FILE...  the same, but our tables are read from a database file

With MEMORY=1KB in the environment, our side has that memory limit, so nearly everything goes
through the temporary file.
"""
import csv, io, math, os, pathlib, re, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parent.parent
DUCK = os.environ.get("BLOODYDUCK") or str(ROOT / "bin/bloodyduck")
LIMIT = ["-memory", os.environ["MEMORY"]] if "MEMORY" in os.environ else []

def ours(db, sql, write=False):
    p = subprocess.run([DUCK, *LIMIT, *(["-readonly", db] if db and not write else []), *([db] if db and write else []), "-csv", "-c", sql], capture_output=True, text=True, timeout=120)
    return p.stdout, p.stderr.strip(), p.returncode

def theirs(db, sql):
    p = subprocess.run(["duckdb", "-no-agent", "-csv", "-nullvalue", "", *([db] if db else []), "-c", sql], capture_output=True, text=True, timeout=120)
    return p.stdout, p.stderr.strip(), p.returncode

def theirs_ro(db, sql):
    p = subprocess.run(["duckdb", "-no-agent", "-readonly", "-csv", "-nullvalue", "", db, "-c", sql], capture_output=True, text=True, timeout=120)
    return p.stdout, p.stderr.strip(), p.returncode

def rows(text):
    return list(csv.reader(io.StringIO(text)))[1:]

LONG = re.compile(r"-?[0-9]*\.?[0-9]*")

def same_cell(a, b):
    if a == b: return True
    # A number with more digits than a double can show is a DECIMAL, and exact.
    if any(LONG.fullmatch(x) and len(x.strip("-0.").replace(".", "")) > 18 for x in (a, b)) and not ("e" in a or "e" in b): return False
    # Booleans and empty lists print alike; numbers may differ in the last digits.
    try: x, y = float(a), float(b)
    except ValueError: return False
    return (math.isnan(x) and math.isnan(y)) or math.isclose(x, y, rel_tol=1e-9, abs_tol=1e-9)

def types(sql):
    """Result types of the last query on both sides, with '' for those that are not DECIMAL."""
    box = subprocess.run([DUCK, "-box", "-c", sql], capture_output=True, text=True, timeout=120).stdout
    a = [x.strip().upper() for x in box.split("\n\u251c")[0].rsplit("\n", 1)[-1].strip("\u2502").split("\u2502")]
    setup, _, query = sql.rpartition("-- end setup\n")
    head, _, query = query.strip().rpartition("; ")
    setup += head + ";"
    b = [r[1] for r in rows(theirs(None, setup.replace(".mode", "--") + "DESCRIBE " + query)[0])]
    return [[t if t.startswith("DECIMAL") else "" for t in x] for x in (a, b)]

def rounded(row):
    """Sort key: the last digits of a number must not decide which rows are compared."""
    def cell(x):
        try: return f"{float(x):.9g}"
        except ValueError: return x
    return [cell(x) for x in row], row

def differ(a, b, ordered, exact=False):
    a, b = ([r or [''] for r in t] for t in (a, b))
    if len(a) != len(b): return f"{len(a)} rows, DuckDB has {len(b)}"
    if not ordered: a, b = sorted(a, key=rounded), sorted(b, key=rounded)
    for i, (x, y) in enumerate(zip(a, b)):
        if len(x) != len(y) or not (x == y if exact else all(map(same_cell, x, y))): return f"row {i}: {x}\n      DuckDB: {y}"
    return None

show_errors = False

def check(name, sql, ours_db=None, theirs_db=None, may_fail=False, ours_sql=None, write=False):
    ordered = "order by" in sql.lower().rsplit(")", 1)[-1]
    a, ea, ca = ours(ours_db, ours_sql or sql, write)
    b, eb, cb = theirs_ro(theirs_db, sql) if theirs_db else theirs(None, sql)
    if "blood trap" in ea: print(f"FAIL {name}: crashed: {ea[:300]}"); return False
    if ca and cb:
        if not may_fail: print(f'FAIL {name}: both fail: {ea} / {eb.splitlines()[0]}'); return False
        if show_errors: print(f'     {name}: {ea}')
        return True
    if ca or cb: print(f"FAIL {name}: {'ours: ' + ea if ca else 'only DuckDB fails: ' + eb.splitlines()[0]}\n     {sql.split('-- end setup')[-1].strip()[-300:]}"); return False
    # In files about DECIMAL every digit counts, and so does the type.
    exact = name.startswith("decimal") or theirs_db is not None
    d = differ(rows(a), rows(b), ordered, exact)
    if exact and not d and not ours_db:
        x, y = types(sql)
        if x != y: d = f"types {x}\n      DuckDB: {y}"
    if d: print(f"FAIL {name}: {d}\n     {sql.split('-- end setup')[-1].strip()[-300:]}"); return False
    return True

def main():
    global show_errors
    if '-v' in sys.argv: sys.argv.remove('-v'); show_errors = True
    ok = total = 0
    if sys.argv[1] == "tpch":
        for q in sorted((ROOT / "bench/tpch").glob("q*.sql")):
            total += 1
            ok += check(q.stem, q.read_text(), str(ROOT / "data/tpch/tpch.bdb"), str(ROOT / "data/tpch/tpch.duckdb"))
    else:
        jobs, files, stored = [], {}, sys.argv[1] == "stored"
        folder = tempfile.TemporaryDirectory()
        for f in sys.argv[2:] or sorted((ROOT / "tests/sql").glob("*.sql")):
            setup, *queries = pathlib.Path(f).read_text().split("-- check\n")
            if not queries: sys.exit(f"{f} checks nothing: it has no line `-- check`")
            if stored:
                files[setup] = f"{folder.name}/{len(files)}.bdb"
                _, e, code = ours(files[setup], setup, write=True)
                if code: sys.exit(f"{f}: {e}")
            for i, q in enumerate(x for part in queries for x in re.split(r";[^;\n]*(?:\n|$)", part.strip() + "\n") if x.strip()):
                jobs.append((f"{pathlib.Path(f).stem}#{i + 1}", setup, q))
        def one(j):
            name, setup, q = j
            if not stored: return check(name, setup + q, may_fail="error" in name)
            # Those that change something get a copy of the file to do it in.
            db, change = files[setup], re.search(r"^\s*(create|insert|update|delete|merge|with|truncate|alter|drop|begin|start|copy|set|use)\b|nextval", q, re.I | re.M)
            if change: db = shutil.copy(db, f"{db}.{name}")
            try: return check(name, setup + q, db, may_fail="error" in name, ours_sql="".join(re.findall(r"^set .*\n", setup, re.M)) + q, write=bool(change))
            finally:
                if change: os.remove(db)
        total = len(jobs)
        with ThreadPoolExecutor(4) as pool: ok = sum(pool.map(one, jobs))
    print(f"{ok} of {total} match DuckDB")
    sys.exit(ok != total or total == 0)

if __name__ == "__main__": main()
