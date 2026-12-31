#!/usr/bin/env python3
"""Queries under a memory limit. Usage: limits.py [answers|memory|larger|failures]

answers    results with several limits, against the same query without one and against DuckDB
memory     a limit holds down the memory that is used
larger     files several times as large as the limit are imported, changed and exported
failures   errors while temporary data is written, and what is left behind
"""
import os, pathlib, resource, signal, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
sys.argv, args = [sys.argv[0], "none"], sys.argv[1:]
import importlib.util
spec = importlib.util.spec_from_file_location("compare", pathlib.Path(__file__).with_name("compare.py"))
cmp = importlib.util.module_from_spec(spec); spec.loader.exec_module(cmp)
DUCK = cmp.DUCK

# In `skew`, most rows have the same key, so splitting by a hash of it gets nowhere.
SETUP = """create table big as select range as id, (range * 7919) % 50021 as k, case when range % 11 = 3 then null else (range * 31) % 977 end as n,
  'text ' || ((range * 104729) % 40009) as s, ((range * 37) % 4000) / 8.0 as f from range(150000);
create table skew as select range as id, case when range % 10 < 7 then 5 else (range * 13) % 9001 end as k, 'v' || (range % 100) as s from range(60000);
create table few as select range as id, range * 3 as k, case when range % 5 = 2 then null else range end as n from range(40);
create table gap as select range as id, case when range % 1000 = 7 then null else range * 2 end as n from range(50000);
"""

def both(kind, a, b, on, cols):
    return f"select {cols} from {a} a {kind} join {b} b on {on}"

QUERIES = [
    # Rows that tie come out in the order they went in, so these are compared as they are.
    ("ties", "= select * from big order by n, f desc"),
    ("nulls first", "= select id, s from big order by n nulls first, s desc, id"),
    ("same key", "= select id from big order by k * 0, 1 - 1"),
    ("texts", "= select s, id from big order by s"),
    ("expression", "= select id from big order by n % 10 desc, -f"),
    ("deep limit", "= select id, k from big order by k, id limit 60000 offset 70000"),
    ("sort below limit", "= select id from (select * from big order by f, id) limit 5"),
    ("self join", "select count(*), sum(a.id * 3 + b.id), sum(length(a.s)) from big a join big b on a.k = b.k"),
    ("two keys", "select count(*), sum(b.f) from big a join big b on a.k = b.k and a.n = b.n"),
    ("extra condition", "select count(*), sum(b.f) from big a join big b on a.k = b.k and a.f < b.f"),
    ("three tables", "select count(*), sum(a.f + b.f + c.id) from big a join big b on a.id = b.k join skew c on c.id = b.id"),
    ("under a group", "select a.k % 7, count(*), max(b.s) from big a left join big b on a.id = b.k group by 1"),
    *[(f"{kind} join", "select count(*), sum(x), sum(y) from (" + both(kind, "big", "gap", "a.id = b.n", "a.id x, b.id y") + ")") for kind in ("left", "right", "full")],
    *[(f"{kind} join, skewed", "select count(*), sum(x), sum(y) from (" + both(kind, "few", "skew", "a.k = b.k", "a.id x, b.id y") + ")") for kind in ("", "left", "right", "full")],
    *[(f"{kind} join by less", "select count(*), sum(x), sum(y) from (" + both(kind, "few", "skew", "a.k < b.id % 90", "a.id x, b.id y") + ")") for kind in ("", "left", "right", "full")],
    ("cross join", "select count(*), sum(a.id * b.id) from few a, skew b"),
    ("exists", "select count(*), sum(id) from big a where exists (select 1 from gap b where b.n = a.k)"),
    ("not exists", "select count(*), sum(id) from big a where not exists (select 1 from gap b where b.n = a.k and b.id > a.n)"),
    ("exists, skewed", "select count(*), sum(id) from few a where exists (select 1 from skew b where b.k = a.k and b.id % 50 > a.id)"),
    ("in", "select count(*), sum(id) from big where k in (select n from gap)"),
    ("not in, with nulls", "select count(*), sum(id) from big where k not in (select n from gap)"),
    ("not in", "select count(*), sum(id) from big where n not in (select n from gap where n is not null)"),
    ("not in nothing", "select count(*), sum(id) from big where n not in (select n from gap where id < 0)"),
    ("except", "select count(*), sum(n) from (select n from big except select n from gap where id > 300)"),
    ("intersect", "select count(*), sum(n) from (select n from big intersect select n from gap)"),
    ("many groups", "select count(*), sum(c), sum(a), min(b), max(d) from (select k, n, count(*) c, sum(f) a, min(s) b, max(id) d from big group by all)"),
    ("average and spread", "select count(*), sum(a), sum(b) from (select k, avg(f) a, stddev(n) b from big group by k)"),
    ("lists", "select count(*), sum(a), sum(length(b)), min(b) from (select k, median(f) a, string_agg(s, ',' order by id) b from big group by k)"),
    ("first and last", "~ select k, first(id), last(id), any_value(n), string_agg(id, ' '), arg_min(id, n), mode(n) from big group by k"),
    ("distinct rows", "select count(*), sum(n) from (select distinct n, s from big)"),
    ("distinct count", "select count(distinct s), count(distinct id), sum(distinct k) from big"),
    ("distinct by group", "select n, count(distinct s), sum(distinct k) from big group by n"),
    ("one large group", "select k = 5, count(distinct id), median(id), max(s) from skew group by 1"),
    ("single group", "select median(id), quantile_cont(f, 0.9), count(distinct s) from big"),
    ("window", "select count(*), sum(r), sum(t) from (select row_number() over (partition by k order by id) r, sum(f) over (partition by k order by id) t from big)"),
    ("windows that share a key", "select sum(r), sum(t), sum(u) from (select rank() over (partition by n, k order by f) r, lag(id) over (partition by k order by id) t, count(*) over (partition by k) u from big)"),
    ("window over all", "select sum(r), sum(t) from (select row_number() over (order by s, id) r, sum(f) over (partition by k order by id) t from big)"),
    ("window, skewed", "select sum(r) from (select row_number() over (partition by k order by id desc) * id r from skew)"),
    ("union all", "select count(*), sum(x) from (select k x from big union all select * from (select id from big order by s) union all select max(id) from big group by k)"),
    ("shared rows", "with t as (select k, sum(f) f, max(s) s from big group by k) select count(*), sum(a.f), sum(b.k), min(b.s) from t a join t b on a.k = b.k + 1"),
    ("scalar subquery", "select count(*) from big where f > (select avg(m) from (select max(f) m from big group by k))"),
    ("correlated subquery", "select sum(id) from big a where f >= (select avg(f) from big b where b.k = a.k)"),
    ("new table", "create table t as select * from big order by s, id; insert into t select * from big order by f; delete from t where k % 3 = 0; select count(*), sum(id), max(s) from t"),
]
LIMITS = ["20KB", "1MB", "8MB"]

def ours(sql, limit=None, folder=None, **more):
    # Statements end with semicolons; only the last has a result.
    head = ([f"set memory_limit = '{limit}';"] if limit else []) + ([f"set temp_directory = '{folder}';"] if folder else [])
    return subprocess.run([DUCK, "-csv", "-c", SETUP + "".join(head) + sql], capture_output=True, text=True, timeout=170, **more)

def answer(job):
    name, sql = job
    how, sql = (sql[0], sql[2:]) if sql[0] in "=~" else ("", sql)
    whole = ours(sql)
    if whole.returncode: return f"{name}: {whole.stderr.strip()}"
    want = cmp.rows(whole.stdout)
    # DuckDB leaves the order of ties, and of rows within a group, open.
    if not how:
        out, err, code = cmp.theirs(None, SETUP + sql)
        if code: return f"{name}: DuckDB fails: {err.splitlines()[0]}"
        d = cmp.differ(want, cmp.rows(out), False)
        if d: return f"{name}: {d}"
    for limit in LIMITS:
        p = ours(sql, limit)
        if p.returncode: return f"{name} with {limit}: {p.stderr.strip()}"
        d = cmp.differ(cmp.rows(p.stdout), want, how == "=")
        if d: return f"{name} with {limit}: {d.replace('DuckDB', 'without')}"
    return None

def answers():
    with ThreadPoolExecutor(4) as pool: bad = [b for b in pool.map(answer, QUERIES) if b]
    for b in bad: print("FAIL", b)
    print(f"{len(QUERIES) - len(bad)} of {len(QUERIES)} queries give the same with {', '.join(LIMITS)} and no limit")
    return not bad

# A process of its own, because the system only tells the highest of all that have ended.
PEAK = "import resource, subprocess, sys; c = subprocess.run(sys.argv[1:]).returncode; print(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss, file=sys.stderr); sys.exit(c)"

def peak(sql, limit):
    """Megabytes of memory at the highest point, without what the system can drop."""
    if sys.platform != "darwin":
        p = subprocess.run([sys.executable, "-c", PEAK, DUCK, "-csv", "-memory", limit, "-c", sql], capture_output=True, text=True, timeout=170)
        assert p.returncode == 0, p.stderr
        return int(p.stderr.split()[-1]) * 1024 / 1e6, p.stdout
    p = subprocess.run(["/usr/bin/time", "-l", DUCK, "-csv", "-memory", limit, "-c", sql], capture_output=True, text=True, timeout=170)
    assert p.returncode == 0, p.stderr
    for line in p.stderr.splitlines():
        if "peak memory footprint" in line: return int(line.split()[0]) / 1e6, p.stdout
    sys.exit("memory: the time command does not tell the peak")

def memory():
    # The rows themselves take no memory, because range() makes them as they are read.
    src = "(select (range * 7919) % 3000017 k, range id, 'some text to carry along ' || range s from range(3000000))"
    ok = True
    for name, sql in [("sort", f"select count(*), max(s) from (select * from {src} order by s)"),
                      ("join", f"select count(*), max(a.s), max(b.s) from {src} a join {src} b on a.k = b.id"),
                      ("group", f"select count(*), max(m) from (select k, max(s) m from {src} group by k)"),
                      ("distinct", f"select count(distinct s) from {src}"),
                      ("window", f"select sum(r), max(s) from (select s, row_number() over (partition by k % 100000 order by s) r from {src})")]:
        (free, a), (tight, b) = peak(sql, "none"), peak(sql, "150MB")
        good = a == b and tight < 400 and tight < free * .8
        ok &= good
        print(f"{'' if good else 'FAIL '}{name}: {free:.0f} MB without a limit, {tight:.0f} MB with 150 MB")
    return ok

def theirs(sql):
    p = subprocess.run(["duckdb", "-no-agent", "-csv", "-c", sql], capture_output=True, text=True, timeout=170)
    assert p.returncode == 0, p.stderr
    return cmp.rows(p.stdout)

def larger():
    """About 400 MB of rows with a limit of 100 MB, in every step from one file to another."""
    ok = True
    check = "select count(*), sum(id), sum(k), sum(n), min(s), max(s), count(q), sum(length(q)) from "
    rows = ("select range as id, range % 97 as k, (range % 1000003) / 8 as n, 'some text to carry along ' || (range * 7919) % 1000003 as s, "
            "case range % 5 when 0 then null when 1 then 'a, b' when 2 then 'say \"' || range % 9 || '\"' when 3 then E'two\\nlines' else 'plain' end as q from range(6000000)")
    with tempfile.TemporaryDirectory() as d:
        csv, db, out = f"{d}/in.csv", f"{d}/x.bdb", f"{d}/out"
        theirs(f"copy ({rows}) to '{csv}'")
        def step(name, sql, want, most=300):
            nonlocal ok
            p = subprocess.run(["/usr/bin/time", "-l", DUCK, db, "-csv", "-memory", "100MB", "-c", sql], capture_output=True, text=True, timeout=170) if sys.platform == "darwin" else None
            if p:
                used = next((int(l.split()[0]) / 1e6 for l in p.stderr.splitlines() if "peak memory footprint" in l), 0)
                code, text = p.returncode, p.stdout
            else:
                p = subprocess.run([sys.executable, "-c", PEAK, DUCK, db, "-csv", "-memory", "100MB", "-c", sql], capture_output=True, text=True, timeout=170)
                # The system counts the pages of mapped files too, which it can drop at any time.
                used, code, text, most = int(p.stderr.split()[-1]) * 1024 / 1e6, p.returncode, p.stdout, 1e9
            d1 = p.stderr if code else cmp.differ(cmp.rows(text), want, False) if want is not None else None
            good = code == 0 and not d1 and used < most
            ok &= good
            print(f"{'' if good else 'FAIL '}{name}: {used:.0f} MB with 100 MB{'' if good else ', ' + str(d1)[:300]}")
        source = f"read_csv('{csv}')"
        whole = theirs(check + source)
        step("read a file", check + source, whole)
        step("create a table", f"create table t as from '{csv}'; {check} t", whole)
        step("copy into a table", f"create table u (id bigint, k int, n double not null, s varchar, q varchar, z int default 7); copy u (id, k, n, s, q) from '{csv}'; {check} u; drop table u", whole)
        want = theirs(f"create table t as from '{csv}'; update t set k = k + 1, s = 'new ' || s where id % 3 = 0; delete from t where id % 10 = 4; {check} t")
        # Takes about 300 MB, a little more or less each time, and 660 MB without a limit.
        step("change it", f"update t set k = k + 1, s = 'new ' || s where id % 3 = 0; delete from t where id % 10 = 4; {check} t", want, 400)
        before = os.path.getsize(db)
        step("take changes back", f"begin; insert into t select * from t; update t set k = 0; delete from t where id > 5; rollback; {check} t", want)
        ok &= os.path.getsize(db) == before
        if os.path.getsize(db) != before: print("FAIL a transaction that is rolled back leaves", os.path.getsize(db) - before, "bytes")
        p = subprocess.run([DUCK, db, "-memory", "100MB", "-c", "insert into t select id, k, n, s, cast(cast(id as decimal(6, 0)) as varchar) from t"], capture_output=True, text=True, timeout=170)
        good = p.returncode == 1 and "Conversion Error" in p.stderr and os.path.getsize(db) == before
        ok &= good
        print(f"{'' if good else 'FAIL '}an import that fails leaves nothing{'' if good else f': {p.stderr} {os.path.getsize(db) - before}'}")
        step("still the same", check + "t", want)
        step("write Parquet", f"copy t to '{out}.parquet'", None)
        step("write CSV", f"copy t to '{out}.csv'", None)
        for e in ("parquet", "csv"):
            diff = cmp.differ(theirs(f"{check} '{out}.{e}'"), want, False)
            ok &= not diff
            if diff: print(f"FAIL DuckDB reads other rows from the {e} file: {diff}")
        # What is not needed any more makes room for the temporary file of the sort.
        for f in (csv, f"{out}.csv"): os.remove(f)
        step("write sorted rows", f"copy (select * from t order by s, id) to '{out}2.parquet'", None, 450)
        diff = cmp.differ(theirs(f"{check} '{out}2.parquet'"), want, False) or cmp.differ(theirs(f"select count(*) from (select s, lag(s) over () p from '{out}2.parquet') where p > s"), [["0"]], False)
        ok &= not diff
        if diff: print(f"FAIL sorted rows: {diff}")
        # Keys: one in order, and one in no order at all.
        os.remove(f"{out}2.parquet")
        step("import with a key", f"create table p (id bigint primary key, k int, n double, s varchar, q varchar, unique (s, id)); insert into p from t; {check} p", want, 450)
        changed = f"update {{0}} set id = -id where id % 5 = 1; delete from {{0}} where id % 7 = 3; {check} {{0}}"
        step("change a key", changed.format("p") + "; select sum(mistakes) from check_indexes()", theirs(f"create table p as from '{out}.parquet'; " + changed.format("p")) + [["sum(mistakes)"], ["0"]], 1500)
        step("drop it", "drop table p", None)
        step("add a column", f"alter table t add column z int default 4; {check} t; select sum(z) from t", want + [["sum(z)"]] + theirs(f"select count(z) * 4 from (select 1 z from '{out}.parquet')"))
        left = sorted(os.listdir(d))
        good = left == ["out.parquet", "x.bdb"]
        ok &= good
        print(f"{'' if good else 'FAIL '}no other files are left{'' if good else ': ' + str(left)}")
    return ok

def failures():
    sort = "select count(*) from (select * from big order by s, id);"
    ok = True
    def expect(name, good, seen=""):
        nonlocal ok
        ok &= bool(good)
        print(f"{'' if good else 'FAIL '}{name}{'' if good else ': ' + str(seen)}")
    with tempfile.TemporaryDirectory() as d:
        p = ours(sort, "1MB", d)
        expect("nothing is left in the folder", p.returncode == 0 and not os.listdir(d), (p.stderr, os.listdir(d)))
        def small_files():
            # Writing past 2 MB fails instead of ending the program, much like a full disk.
            signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
            resource.setrlimit(resource.RLIMIT_FSIZE, (2000000, 2000000))
        p = ours(sort, "1MB", d, preexec_fn=small_files)
        expect("a failed write is reported", p.returncode == 1 and "cannot write temporary data" in p.stderr, p.stderr)
        expect("and leaves nothing either", not os.listdir(d), os.listdir(d))
        cmds = [DUCK, "-csv"]
        text = SETUP + f"set memory_limit = '1MB'; set temp_directory = '{d}/missing';"
        p = subprocess.run(cmds + ["-c", text + sort], capture_output=True, text=True, timeout=170)
        expect("a missing folder is reported", p.returncode == 1 and "no temporary file can be made" in p.stderr, p.stderr)
        p = subprocess.run(cmds + ["-c", text + "select count(*) from few; set temp_directory = '" + d + "';" + sort], capture_output=True, text=True, timeout=170)
        expect("small queries do not need the folder", p.returncode == 0 and p.stdout.split() == ["count_star()", "40", "count_star()", "150000"], p)
        db = os.path.join(d, "x.bdb")
        subprocess.run([DUCK, db, "-c", SETUP], check=True)
        before = pathlib.Path(db).read_bytes()
        p = subprocess.run([DUCK, db, "-memory", "1MB", "-c", "create table t as " + sort], capture_output=True, text=True, timeout=170, preexec_fn=small_files)
        expect("a failed statement leaves the database as it was", p.returncode == 1 and pathlib.Path(db).read_bytes() == before, p.stderr)
        p = subprocess.run([DUCK, db, "-memory", "1MB", "-csv", "-c", sort], capture_output=True, text=True, timeout=170)
        expect("the folder of the database is used and left clean", p.returncode == 0 and os.listdir(d) == ["x.bdb"], (p.stderr, os.listdir(d)))
        # An export takes the place of what was there only when it is complete.
        for name, ending in [("csv", ""), ("parquet", " (format parquet)")]:
            f = pathlib.Path(d, "out." + name)
            f.write_text("old"); f.chmod(0o600)
            link = pathlib.Path(d, "link." + name); link.symlink_to(f.name)
            for q in [f"copy (select cast(cast(range as decimal(6, 0)) as varchar) from range(3000000)) to '{link}'{ending}", f"copy (select range, 'row ' || range * 7919 from range(3000000)) to '{link}'{ending}"]:
                p = subprocess.run([DUCK, "-memory", "1MB", "-c", q], capture_output=True, text=True, timeout=170, preexec_fn=small_files)
                expect(f"a failed export leaves the old {name} file", p.returncode == 1 and f.read_text() == "old" and len(os.listdir(d)) == 3, (p.stderr, os.listdir(d)))
            p = subprocess.run([DUCK, "-memory", "1MB", "-c", f"copy (select range r from range(3000000)) to '{link}'{ending}; select count(*), sum(r) from '{link}'", "-csv"], capture_output=True, text=True, timeout=170)
            expect(f"a link and the permissions of a {name} file stay", p.stdout.split() == ["count_star(),sum(r)", "3000000,4499998500000"] and link.is_symlink() and f.stat().st_mode & 0o777 == 0o600 and len(os.listdir(d)) == 3, (p.stdout, p.stderr, os.listdir(d)))
            f.unlink(); link.unlink()
        p = subprocess.run([DUCK, "-c", "copy (select range r from range(3)) to '/dev/stdout'"], capture_output=True, text=True, timeout=170)
        expect("an export can go to a pipe", p.stdout == "r\n0\n1\n2\n", p)
        p = subprocess.run([DUCK, "-csv", "-c", "select count(*), sum(r) from read_csv('/dev/stdin')"], input="r\n" + "".join(f"{i}\n" for i in range(100000)), capture_output=True, text=True, timeout=170)
        expect("and an import can come from one", p.stdout.split() == ["count_star(),sum(r)", "100000,4999950000"], p)
        head = subprocess.run(["sh", "-c", f"{DUCK} -memory 1MB -csv -c 'from range(100000000); select 1' | head -2"], capture_output=True, text=True, timeout=30)
        expect("nobody reading ends a long result quietly", head.stdout.split() == ["range", "0"] and not head.stderr, head)
        for bad in ["set memory_limit = 'lots'", "set memory_limit = 5", "set color = 'red'", "set memory_limit ="]:
            p = ours(bad)
            expect(f"{bad!r} is refused", p.returncode == 1, p.stdout)
    return ok

def nesting():
    """What is deep or long either works or is refused with a reason. It must never run out of stack."""
    ok = True
    around = {"structs": ("{'a': ", "}"), "brackets": ("(", ")"), "lists": ("[", "]"), "calls": ("abs(", ")"), "cases": ("case when true then ", " end"), "subqueries": ("(select ", ")"), "not": ("not ", ""), "signs": ("- ", "")}
    shapes = {k: (lambda n, a=a, b=b: "select " + a * n + "1" + b * n) for k, (a, b) in around.items()}
    shapes |= {"JSON arrays": lambda n: f"select '{'[' * n + ']' * n}'::json", "JSON objects": lambda n: "select json_pretty('" + '{"a":' * n + "1" + "}" * n + "')", "JSON to lists": lambda n: f"select '{'[' * n + ']' * n}'::json::int" + "[]" * n, "JSON merges": lambda n: "select json_merge_patch(x, x), json_structure(x), json_contains(x, '2'), x->>'$..a' from (select '" + '{"a":' * n + "1" + "}" * n + "'::json x)", "JSON calls": lambda n: "select " + "json_array(" * n + "1" + ")" * n}
    shapes |= {"from": lambda n: "select * from " + "(select * from " * n + "range(2)" + ")" * n, "joins": lambda n: "select * from " + "(" * n + "range(2) t cross join range(1) u" + ")" * n, "plus": lambda n: "select range" + "+1" * n + " from range(9)", "text": lambda n: "select 'a'" + "||'b'" * n, "casts": lambda n: "select 1" + "::int" * n,
        "slices": lambda n: "select l" + "[1:]" * n + " from (select [1] l)", "union": lambda n: " union all ".join(["select 1"] * n), "types": lambda n: "select null::" + "struct(a " * n + "int" + ")" * n, "text of structs": lambda n: "select '" + "{a: " * n + "1" + "}" * n + "'::struct(a int)", "text of lists": lambda n: "select '" + "[" * n + "1" + "]" * n + "'::int[]"}
    for name, make in shapes.items():
        for n in (45, 90, 130, 199, 700, 5000):
            p = subprocess.run([DUCK, "-csv", "-c", make(n)], capture_output=True, text=True, timeout=170)
            good = p.returncode in (0, 1) and "blood" not in p.stderr and (n > 45 or p.returncode == 0 or name.startswith("text of"))
            if not good: ok = False; print(f"FAIL {n} {name}: {p.returncode} {p.stderr[:200]}")
    for word, want in (("or", "5000"), ("and", "0")):
        p = subprocess.run([DUCK, "-csv", "-c", "select count(*) from range(9999) t(x) where " + f" {word} ".join(f"x = {i}" for i in range(5000))], capture_output=True, text=True, timeout=170)
        if p.stdout.split()[1:] != [want]: ok = False; print(f"FAIL 5000 terms with {word}: {p.stdout[:99]} {p.stderr[:200]}")
    if ok: print(f"{len(shapes)} kinds of nesting work or are refused")
    return ok

parts = {"answers": answers, "memory": memory, "larger": larger, "failures": failures, "nesting": nesting}
sys.exit(not all([parts[a]() for a in args or parts]))
