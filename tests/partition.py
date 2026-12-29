#!/usr/bin/env python3
"""Writes folders with COPY ... PARTITION_BY and compares the files and their rows with DuckDB.

partition.py [COUNT] [SEED]     fixed cases, then COUNT random tables (default 60)
"""
import csv, io, os, pathlib, random, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
DUCK = os.environ.get("BLOODYDUCK") or str(pathlib.Path(__file__).resolve().parent.parent / "bin/bloodyduck")

def ours(q, cwd, *more):
    p = subprocess.run([DUCK, *more, "-csv", "-c", q], capture_output=True, text=True, timeout=120, cwd=cwd)
    assert p.returncode in (0, 1), f"crashed with {p.returncode}: {p.stderr[:200]}"
    return p.returncode, p.stdout, p.stderr.strip()

def theirs(q, cwd):
    p = subprocess.run(["duckdb", "-no-agent", "-csv", "-nullvalue", ""], input=q, capture_output=True, text=True, timeout=120, cwd=cwd)
    return p.returncode, p.stdout, p.stderr.strip()

def lines(text):
    """The rows without regard to their order or to which values are quoted."""
    return sorted(map(tuple, csv.reader(io.StringIO(text))))

def tree(root): return {str(p.relative_to(root)) for p in root.rglob("*") if p.is_file()} if root.exists() else None

# Each is run in a folder of its own: statements, the files there after it, and part of the error or the rows.
T = "create table t as select * from (values (2024,1,'a',10),(2024,2,'b/c d',20),(2025,1,null,30),(2025,1,'',40)) v(y,m,s,n);"
COPY = "copy t to 'o' (format parquet, partition_by (y));"
ONE = {"y=2024/data_0.parquet", "y=2025/data_0.parquet"}
CASES = [
    (T + COPY, ONE, ""),
    (T + "copy t to 'o//' (partition_by 'Y')", {"y=2024/data_0.csv", "y=2025/data_0.csv"}, ""),
    (T + "copy (from t) to 'o' (partition_by s, format csv)", {"s=/data_0.csv", "s=__HIVE_DEFAULT_PARTITION__/data_0.csv", "s=a/data_0.csv", "s=b%2Fc%20d/data_0.csv"}, ""),
    (T + "copy t to 'o' (partition_by (m, y)); select m, y, n from 'o/*/*/*.csv' where m = 2", {"m=1/y=2024/data_0.csv", "m=1/y=2025/data_0.csv", "m=2/y=2024/data_0.csv"}, "m,y,n\n2,2024,20\n"),
    (T + COPY + COPY, ONE, "not empty"),
    (T + COPY + COPY.replace("))", "), append)") + "select count(*) c from 'o/*/*.parquet'", ONE | {"y=2024/data_1.parquet", "y=2025/data_1.parquet"}, "c\n8\n"),
    (T + COPY + "delete from t where n <> 10; update t set n = 11;" + COPY.replace("))", "), overwrite_or_ignore true)") + "select sum(n) c from 'o/*/*.parquet'", ONE, "c\n81\n"),
    (T + COPY + "copy t to 'o' (partition_by m, append false, overwrite_or_ignore)", ONE | {"m=1/data_0.csv", "m=2/data_0.csv"}, ""),
    (T + "copy t to 'o' (partition_by (y), overwrite)", None, "OVERWRITE would delete"),
    (T + "copy t to 'o' (partition_by (y), append, overwrite_or_ignore)", None, "only one of"),
    (T + "copy t to 'o' (partition_by (y, Y))", None, "twice"),
    (T + "copy t to 'o' (partition_by (z))", None, "not a column"),
    (T + "copy (select y, y, n from t) to 'o' (partition_by (y))", None, "2 columns"),
    (T + "copy t to 'o' (partition_by (y, m, s, n))", None, "nothing to put"),
    (T + "copy t to 'o' (partition_by (y, m, s, n), write_partition_columns); select n, s from 'o/**/*.csv' where y = 2024 order by n", None, "n,s\n10,a\n20,b/c d\n"),
    (T + "copy t to 'o' (append)", None, "goes with PARTITION_BY"),
    (T + "copy t to 'o/deep' (partition_by y)", None, "does not exist"),
    (T + "copy t to 'o' (format parquet); copy t to 'o' (partition_by y)", None, "is a file"),
    (T + "copy t to 'o' (partition_by repeat)", None, "not a column"),
    ("copy (select 1 k, 2 v limit 0) to 'o' (partition_by k)", set(), ""),
    # The folder that the first one makes goes away again.
    ("copy (select * from (values ('a', 1), (repeat('k', 300), 2)) v(k, v)) to 'o' (partition_by k)", None, "too long"),
    ("copy (select 1 \"a b\", 2 v) to 'o' (partition_by \"a b\"); from 'o/*/*.csv'", {"a%20b=1/data_0.csv"}, "v,a b\n2,1\n"),
    ("copy (select 'x' \"a/b\", 2 v) to 'o' (partition_by \"a/b\"); from 'o/*/*.csv'", {"a%2Fb=x/data_0.csv"}, "v,a/b\n2,x\n"),
    ("copy (select '..' k, 2 v) to 'o' (partition_by k); from 'o/*/*.csv'", {"k=../data_0.csv"}, "v,k\n2,..\n"),
]

def fixed(case):
    sql, files, part = case
    with tempfile.TemporaryDirectory() as tmp:
        code, out, err = ours(sql, tmp)
        got = tree(pathlib.Path(tmp) / "o")
        if files is not None and got != files: return f"{sql}\n     wrote {got}, {err}"
        if files is None and code and "is a file" not in part and got: return f"{sql}\n     failed but left {got}"
        if part and part not in out + err or (code and not part): return f"{sql}\n     {out}{err}"

def same_but_for_case():
    """`a` and `A` are one folder on most Macs, and two elsewhere. Either way no row may get lost."""
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        code, out, err = ours("copy (select * from (values ('A', 1), ('a', 2)) v(k, v)) to 'o' (partition_by k); select k, v from 'o/*/*.csv' order by v", tmp)
        if (root / "o").exists() and out != "k,v\nA,1\na,2\n" or code and ("capital" not in err or (root / "o").exists()): return f"a and A: {out}{err}"
        ours("copy (select 'A' k, 1 v) to 'p' (partition_by k)", tmp)
        code, out, err = ours("copy (select 'a' k, 2 v) to 'p' (partition_by k, append); select k, v from 'p/*/*.csv' order by v", tmp)
        if code == 0 and out != "k,v\nA,1\na,2\n" or code and "capital" not in err: return f"a next to A: {out}{err}"

def denied():
    """Nothing new is left when a file cannot be written."""
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        (root / "o/y=2025").mkdir(parents=True)
        (root / "o/y=2025").chmod(0o555)
        code, _, err = ours(T + "copy t to 'o' (partition_by y, append)", tmp)
        left = sorted(str(p.relative_to(root)) for p in root.rglob("*"))
        (root / "o/y=2025").chmod(0o755)
        if os.getuid() and (code == 0 or "permission denied" not in err or left != ["o", "o/y=2025"]): return f"no permission: {err}, left {left}"

def split_up():
    """With a memory limit, a large folder gets several files, which hold all of the rows."""
    with tempfile.TemporaryDirectory() as tmp:
        ours("copy (select range % 2 as k, range as id, 'row ' || range as s from range(1000000)) to 'o' (format parquet, partition_by k)", tmp, "-memory", "20MB")
        files = tree(pathlib.Path(tmp) / "o") or set()
        got = theirs("select k, count(*) n, sum(id) s, count(distinct s) d from 'o/*/*.parquet' group by all order by k", tmp)[1]
        if len(files) < 4 or got != "k,n,s,d\n0,500000,249999500000,500000\n1,500000,250000000000,500000\n": return f"a large folder: {sorted(files)}, {got}"

KEYS = {
    "small": "(range * 7 + {k}) % {n}", "null": "case when range % 3 = 0 then null else range % {n} end", "text": "'v' || (range % {n})",
    "odd": "['a b', 'x/y', 'p=q', '100%', '', 'é', '日本', '__x', 'a.b', '+', null, '~', '01', '2024-01-01', ' lead'][(range + {k}) % 15 + 1]",
    "day": "date '2023-12-30' + (range % {n})::int", "time": "timestamp '2024-01-01 10:00:00.5' + interval (range % {n}) hour", "flag": "range % 3 = {k} % 3",
    "dec": "((range % {n}) / 4)::decimal(9,2)", "long": "((range % {n} - 1)::decimal(9,0) * 123456789012345678901.5)::decimal(38,1)", "float": "(range % {n}) / 4.0::double", "run": "range // 300", "none": "null::int",
}
COLS = {"i": "(range * 13 + {k})::bigint", "f": "case when range % 7 = 0 then null else range / 8.0::double end", "s": "case when range % 5 = 0 then null when range % 5 = 1 then '' else 'text ' || (range % 50) end",
        "d": "date '2020-01-01' + (range % 900)::int", "b": "range % 2 = 0", "m": "((range * 3) % 1000)::decimal(12,3)", "w": "((range * 7 - 900)::decimal(12,0) * 98765432109876543210.12)::decimal(38,2)", "id": "range::bigint"}

def random_table(seed):
    R = random.Random(seed)
    names = R.sample(list(KEYS), R.choice([1, 1, 1, 2, 2, 3]))
    cols = {f"k_{n}": KEYS[n].format(k=R.randint(0, 9), n=R.choice([2, 5, 12] if len(names) > 1 else [2, 12, 150])) for n in names}
    cols |= {c: COLS[c].format(k=R.randint(0, 9)) for c in ["id", *R.sample(list(COLS)[:-1], R.randint(1, 6))]}
    order = R.sample(list(cols), len(cols))
    source = f"select {', '.join(f'{cols[c]} as {c}' for c in order)} from range({R.choice([1, 10, 1000, 1000, 5000, 150000])})"
    ext, keep = R.choice(["parquet", "parquet", "csv"]), R.random() < 0.2
    # DuckDB reads "" in a CSV file as NULL, and we as empty text.
    if ext == "csv": source = source.replace("then '' else 'text", "then 'e' else 'text")
    by = ", ".join(f"k_{n}" for n in names)
    options = f"format {ext}, partition_by ({by}){', write_partition_columns true' if keep else ''}"
    limit = R.choice([[], [], ["-memory", "300KB"], ["-memory", "20MB"]])
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        code, _, err = theirs(f"copy ({source}) to 'src.parquet' (format parquet); copy (from 'src.parquet') to 'b' ({options});", tmp)
        assert code == 0, err
        say = f"seed {seed}: {limit} {source} ({options})\n     "
        code, _, err = ours(f"copy (from 'src.parquet') to 'a' ({options});", tmp, *limit)
        if code: return say + err
        a, b = tree(root / "a"), tree(root / "b")
        if a != b: return f"{say}only ours {sorted(a - b)[:3]}, only DuckDB's {sorted(b - a)[:3]}"
        deep = "/".join("*" * (len(names) + 1)) + "." + ext
        # Read crosswise. DuckDB has to find the same in both, and we the same as DuckDB.
        for q in (f"select *{', s is null as none' if 's' in cols else ''} from '{{}}/{deep}'", f"select {by}, count(*) n, sum(id) s from '{{}}/{deep}' group by all"):
            want = theirs(q.format("b"), tmp)
            got = [theirs(q.format("a"), tmp), ours(q.format("a"), tmp), ours(q.format("b"), tmp)]
            for who, g in zip(("DuckDB reads ours", "ours reads ours", "ours reads DuckDB's"), got):
                if g[0] or want[0]: return f"{say}{who}: {g[2]} {want[2]}"
                if g[1].splitlines()[0] != want[1].splitlines()[0]: return f"{say}{who}: columns {g[1].splitlines()[0]}, not {want[1].splitlines()[0]}"
                x, y = lines(g[1]), lines(want[1])
                if x != y: return f"{say}{who}: {sorted(set(x) ^ set(y))[:4]}"
        # Within a file the rows keep their order.
        one = sorted(a)[seed % len(a)]
        q = f"select id from read_{ext}('a/{one}'{', header=true' if ext == 'csv' else ''})"
        ids = [int(x) for x in ours(q, tmp)[1].splitlines()[1:]]
        if ids != sorted(ids): return f"{say}{one} is out of order"

if __name__ == "__main__":
    count, seed = ([int(x) for x in sys.argv[1:]] + [60, 1][len(sys.argv) - 1:])[:2]
    with ThreadPoolExecutor(6) as pool:
        bad = [x for x in [*pool.map(fixed, CASES), same_but_for_case(), denied(), split_up()] if x]
        drawn = [x for x in pool.map(random_table, range(seed, seed + count)) if x]
    for x in bad + drawn: print("FAIL", x)
    n = len(CASES) + 3
    print(f"{n - len(bad)} of {n} cases and {count - len(drawn)} of {count} random tables match DuckDB")
    sys.exit(bool(bad or drawn))
