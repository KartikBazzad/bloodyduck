#!/usr/bin/env python3
"""Queries under a memory limit. Usage: limits.py [answers|memory|failures]

answers    results with several limits, against the same query without one and against DuckDB
memory     a limit holds down the memory that is used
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

def peak(sql, limit):
    """Megabytes of memory at the highest point, without what the system can drop."""
    if sys.platform != "darwin":
        # A process of its own, because the system only tells the highest of all that have ended.
        code = "import resource, subprocess, sys; c = subprocess.run(sys.argv[1:]).returncode; print(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss, file=sys.stderr); sys.exit(c)"
        p = subprocess.run([sys.executable, "-c", code, DUCK, "-csv", "-memory", limit, "-c", sql], capture_output=True, text=True, timeout=170)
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
        for bad in ["set memory_limit = 'lots'", "set memory_limit = 5", "set color = 'red'", "set memory_limit ="]:
            p = ours(bad)
            expect(f"{bad!r} is refused", p.returncode == 1, p.stdout)
    return ok

parts = {"answers": answers, "memory": memory, "failures": failures}
sys.exit(not all([parts[a]() for a in args or parts]))
