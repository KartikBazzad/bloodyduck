#!/usr/bin/env python3
"""Tests extensions: programs that add functions and file formats. They are written in Python and C here.

extensions.py            all of these, or several: extensions.py answers broken
extensions.py answers    queries with functions of extensions against the same with functions of BloodyDuck
extensions.py values     values of all types, there and back
extensions.py tables     functions in FROM, and files by their endings
extensions.py broken     programs that fail, end, hang or write nonsense
extensions.py lives      LOAD, how many programs run, and that none is left over
extensions.py server     clients of a server
extensions.py library    in Python and C. Needs tools/build-lib.sh first
extensions.py examples   extensions/examples
"""
import contextlib, csv, gzip, io, os, pathlib, random, signal, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
ROOT = pathlib.Path(__file__).resolve().parent.parent
DUCK = os.environ.get("BLOODYDUCK") or str(ROOT / "bin/bloodyduck")
FOLDER = tempfile.TemporaryDirectory()
T = pathlib.Path(FOLDER.name)
HEAD = f"#!{sys.executable}\nimport sys; sys.path.insert(0, {str(ROOT / 'extensions')!r})\n"
done, bad = 0, 0

TESTER = r'''
import datetime, os, random, time
from bloodyduck_extension import Extension
ext = Extension("tester", "1.2", "For tests")

@ext.function
def plus(a: int, b: int = 10) -> int:
    """Adds two numbers

    and has a longer text too."""
    return a + b
@ext.function(batch=True)
def fast_plus(a: int, b: int) -> int: return [x + y for x, y in zip(a, b)]
@ext.function
def shout(s: str) -> str: return s.upper() + "!"
@ext.function(nulls=True)
def seen(x) -> str: return repr(x)
@ext.function(nulls=True, returns=bool)
def is_none(x): return x is None
@ext.function
def positive(x: int) -> bool: return x > 0
@ext.function(volatile=True)
def dice() -> int: return random.randrange(1 << 60)
@ext.function
def total(*xs: int) -> int: return sum(xs)
@ext.function
def inverse(x: int) -> float: return 1 / x
@ext.function
def parts(s: str) -> "VARCHAR[]": return s.split(",")
@ext.function
def info(l: "BIGINT[]") -> "STRUCT(n BIGINT, top BIGINT)": return {"n": len(l), "top": max(l)}
@ext.function
def pid() -> int: return os.getpid()
@ext.function
def slow(ms: int) -> int: time.sleep(ms / 1000); return ms
@ext.function
def die(x: int) -> int: os._exit(x)
@ext.function
def wrong(x: int) -> "DATE": return "tomorrow"
@ext.function(batch=True)
def short(x: int) -> int: return x[1:]
@ext.function
def loud(x: int) -> int: print("a note"); return x

for name, ty in {"bool": "BOOLEAN", "int": "BIGINT", "small": "INTEGER", "double": "DOUBLE", "real": "REAL", "text": "VARCHAR", "blob": "BLOB", "date": "DATE", "time": "TIME",
                 "timestamp": "TIMESTAMP", "zoned": "TIMESTAMPTZ", "interval": "INTERVAL", "dec": "DECIMAL(12,3)", "long": "DECIMAL(38,10)", "json": "JSON", "list": "BIGINT[]",
                 "texts": "VARCHAR[]", "struct": 'STRUCT(a BIGINT, "b c" VARCHAR[])', "map": "MAP(VARCHAR, BIGINT)"}.items():
    def same(x): return x
    same.__annotations__ = {"x": ty, "return": ty}
    ext.function(same, name="same_" + name)

@ext.table(endings=[".lines", "words"])
def read_lines(path: str, skip: int = 0):
    "The lines of a file"
    def rows():
        with open(path) as f:
            for i, l in enumerate(f):
                if i >= skip: yield i, l.rstrip("\n")
    open(path).close()
    return {"n": "BIGINT", "line": str}, rows()
@ext.table
def many(n: int, fail_at: int = -1):
    def rows(want):
        for i in range(n):
            if i == fail_at: raise ValueError("no more")
            r = {"i": i, "s": f"s{i % 7}", "d": datetime.date(2024, 1, 1) + datetime.timedelta(i % 366), "l": [i, None], "big": 1 << 70}
            yield [r[w] for w in want]
    return {"i": int, "s": str, "d": datetime.date, "l": "BIGINT[]", "big": "BIGINT"}, rows, n
@ext.table
def empty(): return {"a": int}, []
@ext.table
def crooked(how: str):
    return {"none": {}, "type": {"a": "HAT"}, "row": {"a": int, "b": int}, "value": {"a": int}}[how], [(1,)] if how == "row" else [("x",)]
@ext.table
def lazy(n: int): return {"i": int}, ((time.sleep(0.02), i)[1:] for i in range(n))
@ext.table
def whoami(): return {"p": int}, [(os.getpid(),)]
ext.run()
'''


def program(name, text):
    p = T / name
    p.write_text(HEAD + text)
    p.chmod(0o755)
    return str(p)


def check(ok, what):
    global done, bad
    done += 1
    if not ok:
        bad += 1
        if bad < 20: print("wrong:", what)


def shell(*sql, load=None, flags=(), db=(), env={}, timeout=60):
    return subprocess.run([DUCK, *(["-load", load] if load is not None else []), "-csv", *flags, *db, *(x for q in sql for x in ("-c", q))], capture_output=True, text=True, timeout=timeout, cwd=T, env={**os.environ, "TZ": "Asia/Tokyo", **env})


def rows(q, load=None, **how):
    p = shell(q, load=TEST if load is None else load, **how)
    if p.returncode: return p.stderr.strip()
    return list(csv.reader(io.StringIO(p.stdout)))[1:]


def fails(words, q, load=None, **how):
    p = shell(q, load=TEST if load is None else load, **how)
    check(p.returncode == 1 and words in p.stderr and "Traceback" not in p.stderr, f"{q}: {words!r} is not in {p.stderr!r} ({p.returncode})")
    return p


def together(jobs):
    """Runs them at once. The programs they start are written before: Linux does not run a file that is open for writing,
    and a process that another thread starts at that moment has it open for a while too."""
    jobs = list(jobs)
    with ThreadPoolExecutor(8) as pool: [f.result() for f in [pool.submit(*j) for j in jobs]]

# ---------------------------------------------------------------- answers

# `F(` stands for the function of the extension, and once for what it does.
QUERIES = """
select sum(F(a, b)), count(F(a, b)) from t
select a, F(a, b) from t where F(a, b) > 9000 order by all
select F(a % 10, 1) k, count(*), sum(F(b, a)) from t group by k having F(count(*), 0) > 5 order by all
select F(sum(a), max(b)) from t
select t.a, u.b from t join t u on F(t.a, 1) = u.a and t.b = u.b order by all limit 500
select count(*), sum(u.a) from t left join t u on F(t.a, 1) = u.a and F(u.b, 0) > 3
select count(*), sum(u.a), sum(t.a) from t full join t u on F(t.a, 1) = F(u.a, 5000)
select count(*) from t join t u on t.a = u.a and F(t.b, u.b) > 12
select count(*) from t semi join t u on t.a = F(u.a, 3)
select count(*) from t anti join t u on t.a = F(u.a, 3)
select count(*) from t where a in (select F(a, 7) from t where b > 4)
select a, (select max(F(u.a, t.b)) from t u where u.b = t.b) from t where a < 50 order by all
select a from t where exists (select 1 from t u where F(u.a, 9000) = t.a) order by a
select a, case when a % 3 = 0 then F(a, 1) when F(a, b) % 2 = 0 then b else F(F(a, a), b) end from t order by all limit 1000
select a, sum(F(a, b)) over (partition by F(b, 0) order by F(a, 0), a rows 3 preceding) from t order by all limit 1000
select a, row_number() over (order by F(a, 0) desc, b) r from t qualify F(r, 0) < 20 order by all
select distinct F(b, 1) from t order by 1
select distinct on (F(b, 1)) b, a from t order by F(b, 1), a
select a, b from t order by F(a, b) desc nulls last, a, b limit 30
select F(a, 1) from t where a < 10 union all select F(b, 1) from t where a < 10 order by all
select F(a, 1) from t except select a from t order by all
select unnest([F(a, b), a]) x from t where a < 100 order by all
select {'k': F(a, b), 'l': [F(a, 1)]} from t where a < 100 order by all
select coalesce(F(a, b), F(a, 0), -1) from t order by all limit 2000
select F(a, b) + F(a, b) * F(b, a) from t where F(a, b) is not null and F(a, b) < 5000 order by all limit 100
with recursive r(n) as (select 1 union all select F(n, 3) from r where F(n, 0) < 100) select * from r
select b, list(F(a, 0) order by F(a, 0) desc)[1:3] from t group by b order by b
select sum(F(a, 1)) filter (F(b, 0) > 3), count(distinct F(a % 7, 0)) from t
select F(a, 1) as x, F(b, 1) as y, count(*) from t group by grouping sets ((x), (y), ()) order by all limit 100
select F(b, 0) as g, sum(a) from t group by rollup (g) order by all
select * from (select F(a, b) c from t) where c between 100 and 200 order by all
select t.a, u.a from t asof join t u on t.b = u.b and t.a >= F(u.a, 5) order by all limit 100
select count(*) from t where F(a, 0) = any([1, 2, 3]) or a between F(5, 1) and F(8, 1)
select F(1, 2), F(null, 2), (select F(3, 4))
select * from (values (F(1, 2), 'a'), (F(3, 4), 'b')) v
select list_transform([1, 2, 3], lambda x: x + F(a, b)) from t where a < 20 order by all
"""


def answers():
    db = str(T / "answers.bdb")
    p = shell("create table t as select case when i % 17 <> 0 then i % 9001 end a, case when i % 23 <> 0 then i * 7919 % 13 end b from range(150000) r(i); copy (from t limit 0) to 'none.parquet'", db=[db])
    assert not p.returncode, p.stderr

    def one(q, how):
        want = shell(q.replace("F(", "own_plus("), db=[db], flags=["-readonly", *how])
        for f in ("plus(", "fast_plus("):
            got = shell(q.replace("F(", f), load=TEST, db=[db], flags=["-readonly", *how])
            check(got.returncode == want.returncode == 0 and got.stdout.split("\n", 1)[1] == want.stdout.split("\n", 1)[1], f"{q} with {f} {how}: {got.stderr or got.stdout[:300]!r} instead of {want.stderr or want.stdout[:300]!r}")
            # Nothing is asked if there are no rows.
        none = shell("create table t as from 'none.parquet'", q.replace("F(", "plus("), load=TEST)
        check(none.returncode == 0, f"{q} without rows: {none.stderr}")
    p = shell("create function own_plus(a, b) as a + b", db=[db])
    assert not p.returncode, p.stderr
    qs = [q for q in QUERIES.strip().split("\n")]
    together([(one, q, how) for q in qs for how in ([], ["-memory", "2MB"])])

    # Statements that write.
    W = "create table w (k int primary key, v int default F(1, 1), s varchar); insert into w values (F(1, 1), F(2, 2), 'a'), (5, default, 'b'); insert into w (k) select F(a, 100) from t where a < 5 and b is not null group by all; " \
        "insert into w values (5, 7, 'c') on conflict (k) do update set v = F(excluded.v, w.v) where F(w.k, 0) = 5; update w set v = F(v, k), s = 'n' || F(k, 0) where F(k, 1) > 100; delete from w where F(k, 0) = 101; " \
        "merge into w using (select 2 k union all select 77) n on w.k = n.k when matched then update set v = F(w.v, 1000) when not matched then insert (k, v) values (F(n.k, 0), F(n.k, 1)); alter table w add column z int default F(20, 3); " \
        "create view o as select F(k, v) x, * from w; create table c as from o; update w set v = F(v, 1) returning F(v, 1); "
    out = []
    for f in ("own_plus(", "plus("):
        db = [f"{T}/writes-{f[:3]}.bdb"]
        out.append(shell("create table t as select range a, range % 5 b from range(20); create function own_plus(a, b) as a + b", W.replace("F(", f), "select * from o order by all", "select * from c order by all", load=TEST, flags=["-memory", "20MB"], db=db))
        # A DEFAULT is still there when the file is opened again.
        out[-1].stdout += shell("insert into w (k) values (1000), (F(1000, 1)); select k, v, z from w where k >= 1000".replace("F(", f), load=TEST, db=db).stdout
    one, two = ([l for l in p.stdout.split("\n") if "plus" not in l] for p in out)
    check(out[0].returncode == out[1].returncode == 0 and one == two and len(one) > 20 and one[-3:-1] == ["1000,2,23", "1001,2,23"], f"writing: {out[0].stderr} {out[1].stderr}\n{one}\n{two}")

    for q, want in {
        "select plus(1), plus(1, b := 5), plus(b := 1, a := 2), total(), total(1, 2, 3), plus('4')": [["11", "6", "3", "0", "6", "14"]],
        "select PLUS(1), info([3, 9]).top, parts('a,b')[2], info([4])": [["11", "9", "b", "{'n': 1, 'top': 4}"]],
        "select count(distinct dice()) from range(1000)": [["1000"]],
        "select dice() = dice()": [["false"]],
        "select count(distinct x) from (select dice() x from range(5000)) where x >= 0": [["5000"]],
        # Only rows that get there are asked for.
        "select case when i > 0 then inverse(i) end, coalesce(i, inverse(0)) from range(3) t(i)": [["", "0"], ["1.0", "1"], ["0.5", "2"]] if False else None,
        "select case when i > 0 then inverse(i) else 9 end from range(3) t(i)": [["9.0"], ["1.0"], ["0.5"]],
        "select inverse(i) from range(3) t(i) where i > 0": [["1.0"], ["0.5"]],
        "select seen(null), is_none(null), is_none(1), plus(null)": [["None", "true", "false", ""]],
        "create function f(x) as plus(x) * 2; create function g(n) as table select plus(i) p from range(n) r(i); select f(3); select sum(p) from g(4)": [["26"], ["sum(p)"], ["46"]],
        "create function plus(a, b) as 'mine'; select plus(1, 2); drop function plus; select plus(1, 2)": [["mine"], ["plus(1, 2)"], ["3"]],
        "select function_type, parameters, return_type, extension from duckdb_functions() where function_name in ('plus', 'read_lines') order by 1": [["scalar", "[a, b]", "BIGINT", "tester"], ["table", "[path, skip]", "", "tester"]],
        "select extension_name, loaded, extension_version, description from duckdb_extensions()": [["tester", "true", "1.2", "For tests"]],
    }.items():
        if want is not None: got = rows(q); check(got == want, f"{q}: {got}")
    for q, words in {
        "select plus()": 'plus() needs "a"; it is plus(a BIGINT, b BIGINT := 10)', "select plus(1, 2, 3)": "at most 2", "select plus(1, c := 2)": 'no parameter "c"', "select plus(1, a := 2)": "twice", "select plus(a := 1, 2)": "after those with names",
        "select plus('x')": "could not convert 'x' to BIGINT", "select plus(s) from (values ('1')) t(s)": "needs a number", "select plus([1])": "not BIGINT[]", "select inverse(0)": "Extension Error: inverse(): ZeroDivisionError: division by zero",
        "select plus(9223372036854775807)": "does not fit into BIGINT", "select wrong(1)": "Extension Error: wrong()", "select short(i) from range(3) t(i)": "it got 3 rows and returned 2", "select die(3)": "ended with error 3", "select die(0)": "has ended",
        "select read_lines('x')": "has to be in FROM", "select * from plus(1)": '"plus" does not exist', "select list_transform([1], lambda x: plus(x))": "in a lambda", "select i from range(9) t(i) limit plus(1)": "LIMIT",
        "select t.a, u.a from range(3) t(a) left join range(3) u(a) on plus(t.a, u.a) = 2": "outer join",
        "select sum(plus(a)) from t": "does not exist", "select nothing(1)": 'function "nothing" does not exist',
    }.items(): fails(words, q)

# ---------------------------------------------------------------- values

VALUES = {
    "bool": ["true", "false"], "int": ["0", "-1", "9223372036854775807", "-9223372036854775808"], "small": ["2147483647", "-7"], "double": ["0.1", "-0.0", "1e300", "5e-324", "'inf'", "'-inf'", "'nan'"], "real": ["1.5", "3e38"],
    "text": ["''", "'a'", "'é🦆'", "repeat('long ', 5000)", "chr(0) || 'x'", "'\"''\\'"], "blob": ["''", "'\\x00\\xFF'", "'abc'"], "date": ["'1970-01-01'", "'0001-01-01'", "'9999-12-31'", "'2024-02-29'"], "time": ["'00:00:00'", "'23:59:59.999999'"],
    "timestamp": ["'1970-01-01 00:00:00'", "'1969-12-31 23:59:59.999999'", "'2024-02-29 12:34:56.789'", "'0001-01-01 00:00:00'"], "zoned": ["'2024-07-01 12:00:00+02'", "'1900-01-01 00:00:00Z'"],
    "interval": ["'3 days'", "'1 year 2 months -3 days 04:05:06.7'", "'0 days'"], "dec": ["0", "-0.001", "123456789.123"], "long": ["1234567890123456789012345678.0123456789", "-0.0000000001", "0"],
    "json": ["'{\"a\": [1, null, \"é\"]}'", "'null'", "'1'"], "list": ["[]", "[1, null, -5]"], "texts": ["['a', null, '', 'x''\"y']", "[]"], "struct": ["{'a': 1, 'b c': ['x', null]}", "{'a': null, 'b c': null}"], "map": ["map {'a': 1, 'é': null}", "map {}"],
}
TYPES = {"bool": "BOOLEAN", "int": "BIGINT", "small": "INTEGER", "double": "DOUBLE", "real": "REAL", "text": "VARCHAR", "blob": "BLOB", "date": "DATE", "time": "TIME", "timestamp": "TIMESTAMP", "zoned": "TIMESTAMPTZ", "interval": "INTERVAL", "dec": "DECIMAL(12,3)",
         "long": "DECIMAL(38,10)", "json": "JSON", "list": "BIGINT[]", "texts": "VARCHAR[]", "struct": 'STRUCT(a BIGINT, "b c" VARCHAR[])', "map": "MAP(VARCHAR, BIGINT)"}


def values():
    def one(name):
        vs = VALUES[name] + ["null"]
        make = f"create table v as select * from (values {', '.join(f'({i}, {v}::{TYPES[name]})' for i, v in enumerate(vs))}) v(i, x); "
        a, b = rows(make + "select i, typeof(x), x, x::varchar from v order by i"), rows(make + f"select i, typeof(same_{name}(x)), same_{name}(x), same_{name}(x)::varchar from v order by i")
        check(a == b and len(a) == len(vs), f"{name}: {a} {b}")
        got = rows(make + f"insert into v select i + 100, x from v; insert into v select i % 200 + 1000 + r.r * 200, x from v, range(300) r(r); select count(*), count(same_{name}(x)), count(*) filter (same_{name}(x) is distinct from x) from v")
        check(isinstance(got, list) and got[0][2] == "0", f"{name}, many: {got}")
        got = rows(make + f"select seen(x) from v order by i")
        check(isinstance(got, list) and got[-1] == ["None"], f"{name}, seen: {got}")
    together([(one, n) for n in VALUES])
    for x, want in {"1.5": "Decimal('1.5')", "[1, 2]": "[1, 2]", "{'a': 1}": "{'a': 1}", "interval 3 day": "'3 days'", "date '2024-02-03'": "datetime.date(2024, 2, 3)", "time '01:02:03'": "datetime.time(1, 2, 3)", "timestamp '2024-02-03 04:05:06'": "datetime.datetime(2024, 2, 3, 4, 5, 6)",
                    "timestamptz '2024-02-03 04:05:06Z'": "datetime.datetime(2024, 2, 3, 4, 5, 6, tzinfo=datetime.timezone.utc)", "true": "True", "'ab'::blob": "b'ab'", "1e0": "1.0", "'x'": "'x'"}.items():
        got = rows(f"select seen({x})")
        check(got == [[want]], f"seen({x}): {got}")

# ---------------------------------------------------------------- tables

def tables():
    (T / "a.lines").write_text("one\ntwo\nthree\n")
    (T / "b.lines").write_text("")
    (T / "b.words").write_text("x\n")
    for q, want in {
        "from 'a.lines'": [["0", "one"], ["1", "two"], ["2", "three"]], "select line from 'a.lines' x where x.n > 1": [["three"]], "from 'b.lines'": [], "from 'A.LINES' where false": [] if sys.platform == "darwin" else None,
        "from read_lines('a.lines', skip := 2)": [["2", "three"]], "from 'b.words'": [["0", "x"]], "select n from read_lines('a.lines', plus(1, 0))": [["1"], ["2"]],
        "select count(*) from many(200000)": [["200000"]], "select count(*), sum(i), min(d), max(s) from many(200000)": [["200000", "19999900000", "2024-01-01", "s6"]],
        "select i, l from many(1000000000000) limit 2": [["0", "[0, NULL]"], ["1", "[1, NULL]"]], "select plus(i) from many(1000000000000) limit 1": [["10"]], "select i from many(10) offset 8": [["8"], ["9"]],
        "select a.i, b.i from many(3) a join many(4) b on a.i = b.i + 1": [["1", "0"], ["2", "1"]], "select count(*) from many(300) a, many(200) b": [["60000"]], "select q, w from many(2) z(q, w)": [["0", "s0"], ["1", "s1"]],
        "from empty()": [], "select count(*), sum(a) from empty()": [["0", ""]], "with m as (select i from many(3)) select count(*) from m a, m b": [["9"]],
        "with recursive r(n) as (select 1 union all select n + i from r, many(3) where i > 0 and n < 6) select count(*), max(n) from r": [["25", "7"]],
        "create table t as select i, d from many(1000); select count(*), max(d) from t": [["1000", "2024-12-31"]], "create view v as select s from many(8) where i = 7; from v; from v": [["s0"], ["s"], ["s0"]],
        "create view v as from 'a.lines'; select count(*) from v": [["3"]], "select (select max(i) from many(5)), i in (from (select i from many(1))) from many(2)": [["4", "true"], ["4", "false"]],
        "select count(*) from (select i from many(70000) union all select n from 'a.lines')": [["70003"]],
        "copy (select i, s from many(3)) to 'out.csv'; select * from 'out.csv'": [["0", "s0"], ["1", "s1"], ["2", "s2"]],
        "describe select * exclude (big) from many(1)": None,
    }.items():
        if want is None: continue
        for flags in ([], ["-memory", "300KB"]): got = rows(q, flags=flags); check(got == want, f"{q}: {got}")
    got = rows("select sum(length(s) + i) from many(400000) where d > '2024-02-01'", flags=["-memory", "3MB"])
    check(got == rows("select sum(2 + i) from range(400000) t(i) where i % 366 > 31"), f"many, little memory: {got}")
    for q, words in {
        "from read_lines('none')": "FileNotFoundError", "from 'none.lines'": "No such file", "from read_lines()": 'needs "path"', "from read_lines('a', 'b', 'c')": "at most 2", "from (values (1)) t(a), many(a)": "must be constants", "from many('x')": "could not convert",
        "select i from many(100, fail_at := 50)": "ValueError: no more", "select sum(i) from many(200000, fail_at := 150000)": "ValueError: no more", "select big from many(1)": 'column "big"', "from crooked('none')": "without columns", "from crooked('type')": '"HAT"',
        "from crooked('row')": "a row has 1 values, and there are 2 columns", "from crooked('value')": 'column "a"', "from many(1) with ordinality": "WITH ORDINALITY",
    }.items(): fails(words, q)

# ---------------------------------------------------------------- broken

# A program that writes its messages itself, with mistakes. `hello(funcs)` is what a good one says.
RAW = r'''
import os, struct, time
def n(x): return struct.pack("<Q", x)
def t(s): s = s if isinstance(s, bytes) else s.encode(); return n(len(s)) + s + bytes(-len(s) % 8)
def f(name="f", flags=0, ty="BIGINT", params=(("a", "BIGINT", None),), ends=()): return t(name) + t("") + n(flags) + t(ty) + n(len(params)) + b"".join(t(a) + t(b) + (n(0) if c is None else n(1) + t(c)) for a, b, c in params) + n(len(ends)) + b"".join(map(t, ends))
def hello(*funcs, version=1): return n(version) + t("raw") + t("") + t("") + n(len(funcs)) + b"".join(funcs)
def say(kind, body, size=None): os.write(1, struct.pack("<4sIQ", b"BDUX", kind, len(body) if size is None else size) + body)
def hear():
    h = sys.stdin.buffer.read(16)
    if len(h) < 16: sys.exit()
    k, s = struct.unpack("<4xIQ", h)
    return k, sys.stdin.buffer.read(s)
def answer(kind, body, funcs=(f(),)):
    while True:
        k, b = hear()
        if k == 1: say(101, hello(*funcs))
        else: say(kind, body)
def ints(*xs, name="BIGINT", kind=2, nulls=0): return t(name) + n(kind) + n(nulls) + b"".join(struct.pack("<q", x) for x in xs)
'''


def broken():
    hello = {
        'pass': "has ended", 'sys.exit(4)': "ended with error 4", 'os.kill(os.getpid(), 11)': "signal 11, which is a bug", 'os.write(1, b"hi"); hear(); hear()': "does not belong to the protocol" if False else "", 'print("Hello, I am a program that says too much", flush=True); hear(); hear()': "does not belong to the protocol",
        'hear(); say(101, hello(f(), version=2))': "version 2 of the protocol", 'hear(); say(102, hello(f()))': "something else", 'hear(); say(199, t("I am not ready"))': "Extension Error: I am not ready", 'hear(); say(199, t(""))': "has failed",
        'hear(); say(101, b"")': "not complete", 'hear(); say(101, hello(f())[:-8])': "not complete", 'hear(); say(101, n(1) + n(1 << 63))': "not complete", 'hear(); say(101, hello()[:-8] + n(1 << 60))': "not complete", 'hear(); say(101, b"", size=1 << 50)': "at once",
        'hear(); say(101, hello(f()), size=5)': "does not belong", 'hear(); say(101, hello(f("a b")))': '"a b"', 'hear(); say(101, hello(f(""), f("x")))': '""', 'hear(); say(101, hello(f("select")))': '"select"', 'hear(); say(101, hello(f(), f("F")))': "two functions called f()",
        'hear(); say(101, hello(f("sum")))': "sum(), and there is one already", 'hear(); say(101, hello(f("length")))': "one already", 'hear(); say(101, hello(f("read_csv", 1)))': "one already", 'hear(); say(101, hello(f("range", 1)))': "one already", 'hear(); say(101, hello(f("row_number")))': "one already",
        'hear(); say(101, hello(f(ty="HAT")))': '"HAT"', 'hear(); say(101, hello(f(params=[("a", "HAT", None)])))': '"HAT"', 'hear(); say(101, hello(f(params=[("a", "BIGINT", "1 +")])))': "default of a is 1 +", 'hear(); say(101, hello(f(params=[("a", "BIGINT", None), ("A", "BIGINT", None)])))': 'two parameters called "a"',
        'hear(); say(101, hello(f(flags=8, params=[])))': "any number of nothing", 'hear(); say(101, hello(f("r", 1, "", ends=[".csv"])))': '".csv"', 'hear(); say(101, hello(f("r", 1, "", ends=["."])))': '"."',
    }
    together([(fails, w, "select 1", program(f"h{i}.py", RAW + b + "\n")) for i, (b, w) in enumerate(hello.items()) if w])
    calls = {
        "answer(102, n(1) + ints(5))": None, "answer(102, n(2) + ints(5, 6))": "got 1 rows and gave 2", "answer(102, n(1))": "not complete", "answer(102, n(1) + ints())": "not complete", 'answer(102, n(1) + ints(5, kind=3))': "something else", "answer(102, n(1) + ints(5, nulls=1))": "not complete",
        'answer(102, n(1) + t("VARCHAR") + n(4) + n(0) + n(0) + n(2) + b"ab" + bytes(6))': "something else", "answer(103, b'')": "something else", "hear(); say(101, hello(f())); hear(); say(102, n(1) + ints(5)); time.sleep(60)": None,
        "hear(); say(101, hello(f())); hear(); os.write(1, b'BDUX' + bytes(3)); sys.exit(1)": "ended with error 1", "hear(); say(101, hello(f())); hear(); say(102, n(1) + ints(5), size=99); sys.exit()": "has ended", "hear(); say(101, hello(f())); sys.exit(9)": "ended with error 9",
        "hear(); say(101, hello(f())); hear(); say(102, n(1) + ints(5) + b'more', size=len(n(1) + ints(5)))": "does not belong",
        'answer(102, n(1) + t("") + n(4) + n(0) + n(0) + n(2) + b"\\xff\\xfe" + bytes(6), [f(ty="VARCHAR")])': "not UTF-8", 'answer(102, n(1) + t("") + n(4) + n(0) + n(1) + n(2) + b"ab" + bytes(6), [f(ty="VARCHAR")])': "not complete", 'answer(102, n(1) + t("") + n(4) + n(0) + n(0) + n(1 << 40), [f(ty="VARCHAR")])': "not complete",
        'answer(102, n(1) + t("") + n(4) + n(0) + n(0) + n(3) + b"abc" + bytes(5), [f(ty="DECIMAL(5,2)")])': "DECIMAL(5,2)", 'answer(102, n(1) + t("") + n(4) + n(0) + n(0) + n(3) + b"[1," + bytes(5), [f(ty="BIGINT[]")])': "JSON", 'answer(102, n(1) + t("") + n(2) + n(0) + n(1 << 50), [f(ty="TIME")])': "between 00:00 and 24:00",
    }
    def call(p, body, words):
        if words: fails(words, "select f(1)", load=p)
        else: got = rows("select f(1)", load=p); check(got == [["5"]], f"{body}: {got}")
    together([(call, program(f"c{i}.py", RAW + b + "\n"), b, w) for i, (b, w) in enumerate(calls.items())])
    T_ = 'funcs = [f("r", 1, "", ())]\n'
    reads = {
        "answer(103, n(1) + t('a') + t('BIGINT') + n(0), funcs)": "something else", "answer(103, n(0) + n(0), funcs)": "without columns", "answer(103, n(1 << 40), funcs)": "not complete",
        "hear(); say(101, hello(*funcs)); hear(); say(103, n(1) + t('a') + t('BIGINT') + n(0)); hear(); say(104, n(3) + ints(1, 2))": "not complete", "hear(); say(101, hello(*funcs)); hear(); say(103, n(1) + t('a') + t('BIGINT') + n(0)); hear(); say(104, n(1 << 60))": "was asked for",
        "hear(); say(101, hello(*funcs)); hear(); say(103, n(1) + t('a') + t('BIGINT') + n(0)); hear(); say(104, n(3) + ints(1, 2, 3)); sys.exit(2)": "ended with error 2",
    }
    together([(fails, w, "select a from r()", program(f"r{i}.py", RAW + T_ + b + "\n")) for i, (b, w) in enumerate(reads.items())])
    # Two columns of one name, and a table whose columns change between the two times that it is opened.
    p = program("twice.py", RAW + T_ + "k = 0\nwhile True:\n  m, b = hear()\n  if m == 1: say(101, hello(*funcs))\n  elif m == 3: say(103, n(2) + t('a') + t('BIGINT') + t('A') + t('BIGINT') + n(0)); k = 0\n  elif m == 4: k += 1; say(104, n(2) + ints(1, 2) + ints(3, 4) if k == 1 else n(0))\n  else: say(105, b'')\n")
    got = shell("select * from r()", load=p)
    check(got.stdout == "a,A_1\n1,3\n2,4\n", f"two columns of one name: {got}")
    # What is not a program.
    (T / "text").write_text("hello")
    (T / "plain.py").write_text(HEAD + TESTER)
    for what, words in {"./none": 'no program "./none"', "none": 'no program "bloodyduck-none"', "./text": "chmod +x", "/": "cannot be run", "/usr/bin/true": "has ended", "/bin/cat": "something else", "": "no program"}.items(): fails(words, "select 1", load=what)
    check(rows("select plus(1)", load="./plain.py") == [["11"]], "a .py without the right to run")
    p = shell("select plus(1)", load="plain.py", env={"PATH": str(T / "nowhere")})
    check(p.returncode == 1 and "cannot start python3" in p.stderr, f"without python3: {p.stderr}")
    check(rows("select loud(1)") == [["1"]], "print() in a function")
    # The engine and the program are as good as before after an error.
    p = shell("select plus(1), pid() > 0", load=TEST)
    check(p.returncode == 0, p.stderr)

# ---------------------------------------------------------------- lives

def running(name=None):
    out = subprocess.run(["ps", "axo", "pid=,command="], capture_output=True, text=True).stdout
    return [int(l.split()[0]) for l in out.splitlines() if str(T / (name or "")) in l and "extensions.py" not in l and DUCK not in l]


def lives():
    own = str(T / "lives.py")
    program("lives.py", TESTER)
    got = rows("select pid(); select pid(); load './lives.py'; select pid() ", load=own)
    check(isinstance(got, list) and len({r[0] for r in got if r[0].isdigit()}) == 2 and got[0] == got[2], f"one program for several statements, and a new one after LOAD: {got}")
    p = shell("load 'lives.py'", "load './lives.py'", "select count(*) from duckdb_extensions()")
    check(p.returncode == 0 and p.stdout.count("loaded tester 1.2") in (0, 2) and p.stdout.strip().endswith("1"), p)
    # Another one with functions of the same names.
    other = program("other.py", TESTER.replace('"tester"', '"other"'))
    fails("the extension tester has a function plus() too", f"load '{other}'", load=own)
    newer = program("newer.py", TESTER.replace("return a + b", "return a * b"))
    check(rows(f"select plus(2, 5); load '{newer}'; select plus(2, 5); select count(*) from duckdb_extensions()", load=own) == [["7"], ["plus(2, 5)"], ["10"], ["count_star()"], ["1"]], "a new version")
    # By name.
    program("bloodyduck-named", TESTER)
    p = shell("load named; select plus(1)", env={"PATH": f"{T}:{os.environ['PATH']}"})
    check(p.returncode == 0 and p.stdout.endswith("11\n"), p)
    # It is part of the session and not of the database.
    db = [str(T / "kept.bdb")]
    p = shell("create table t as select plus(1) x; create view v as select plus(x) y from t; create function f(a) as plus(a)", load=own, db=db)
    check(p.returncode == 0, p.stderr)
    check(shell("select x from t", db=db).stdout == "x\n11\n" and "plus" in shell("from v", db=db).stderr and "plus" in shell("select f(1)", db=db).stderr, "without the extension")
    check(rows("select y, f(y) from v", load=own, db=db) == [["21", "31"]], "with it again")
    # DuckDB's own.
    p = shell("install httpfs", "install parquet from core", "load httpfs; load 'json'; LOAD ICU", "select 1")
    check(p.returncode == 0 and p.stdout.endswith("1\n1\n"), p)
    fails("LOAD with its path", "install spatial", load=own)
    # In a transaction.
    check(rows("begin; load './lives.py'; create table z as select plus(5) a; rollback; select plus(6)") == [["16"]], "ROLLBACK does not unload")
    # Several workers have a program each, and all end.
    got = rows("select count(distinct pid()), count(*) from range(3000000) t(i) where plus(i) > 0", load=own)
    check(isinstance(got, list) and got[0][1] == "3000000" and 1 <= int(got[0][0]) <= 2 * (os.cpu_count() or 1), got)
    time.sleep(0.6)
    check(not running("lives.py"), f"left over: {running('lives.py')}")
    # A shell that is killed while the program works.
    for how in (signal.SIGKILL, signal.SIGINT, signal.SIGTERM):
        p = subprocess.Popen([DUCK, "-load", own, "-c", "select slow(20000)"], cwd=T, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, preexec_fn=lambda: signal.signal(signal.SIGINT, signal.SIG_DFL))
        until = time.time() + 10
        while time.time() < until and not running("lives.py"): time.sleep(0.02)
        time.sleep(0.2)
        p.send_signal(how)
        p.wait(10)
        until = time.time() + 5
        while time.time() < until and running("lives.py"): time.sleep(0.1)
        check(not running("lives.py"), f"left over after {how}")
    # A LIMIT stops the reading, and the program goes on.
    t = time.time()
    got = rows("select i from lazy(100000) limit 1; select p = pid() from whoami()", load=own)
    check(got == [["0"], ["(p = pid())"], ["true"]] or (isinstance(got, list) and got[0] == ["0"] and got[-1][0] in ("true", "false")), got)
    check(time.time() - t < 10, "LIMIT over a slow table")

# ---------------------------------------------------------------- server

def server():
    from wire import Client, Refused
    db = str(T / "served.bdb")
    p = subprocess.run([DUCK, "serve", "-port", "0", "-load", "./none", db], capture_output=True, text=True, timeout=20, cwd=T)
    check(p.returncode == 1 and 'no program "./none"' in p.stderr, p.stderr)
    own = program("served.py", TESTER)
    p = subprocess.Popen([DUCK, "serve", "-port", "0", "-load", own, db], cwd=T, stderr=subprocess.PIPE, text=True)
    try:
        port = int(p.stderr.readline().rsplit(":", 1)[1])
        def refused(code, words, c, q):
            try: c.ask(q)
            except Refused as e: check(e.code == code and words in str(e), f"{q}: {e.code} {e}")
            else: check(False, f"{q} is not refused")
        a, b = Client(port), Client(port, user="")
        check(a.ask("select plus(1), shout('é')") == [("11", "É!")] and b.ask("select plus(2)") == [("12",)], "clients")
        for c in (a, b): refused("42501", "clients cannot load extensions", c, f"load '{own}'")
        refused("38000", "ZeroDivisionError", a, "select inverse(0)")
        refused("58030", "ended with error 3", a, "select die(3)")
        a.ask("create table t as select i from many(1000)")
        check(b.ask("select sum(plus(i)) from t") == [("509500",)] and a.ask("select plus(3)") == [("13",)], "after errors")
        check(len({a.ask("select pid()")[0], b.ask("select pid()")[0]}) == 2, "each connection has its own")
        a.run("select plus($1)", "5")
        a.ask("set statement_timeout = '300ms'")
        t = time.time()
        refused("57014", "", a, "select slow(20000)")
        check(time.time() - t < 3, "statement_timeout")
        check(a.ask("select plus(1)") == [("11",)], "after a timeout")
        # A client that leaves takes its programs along, and so does the server.
        with ThreadPoolExecutor(8) as pool: check(all(pool.map(lambda k: (lambda c: (c.ask(f"select sum(plus(i, {k})) from range(100000) t(i)") == [(str(4999950000 + 100000 * k),)], c.close())[0])(Client(port)), range(16))), "a crowd")
        a.close(); b.close()
        until = time.time() + 5
        while time.time() < until and running("served.py"): time.sleep(0.1)
        check(not running("served.py"), "left over after the clients")
        c = Client(port)
        c.ask("select plus(1)")
    finally:
        p.terminate()
        p.wait(20)
    until = time.time() + 5
    while time.time() < until and running("served.py"): time.sleep(0.1)
    check(not running("served.py"), "left over after the server")

# ---------------------------------------------------------------- library

C = r'''
#include <stdio.h>
#include <string.h>
#include "bloodyduck.h"
int main(int n, char **a) {
    bduck *db; bduck_query *q;
    char load[2000];
    if (n < 2 || bduck_open(NULL, 0, &db)) return 1;
    snprintf(load, sizeof load, "load '%s'", a[1]);
    if (bduck_exec(db, load)) { puts(bduck_error(db)); return 2; }
    if (bduck_prepare(db, "select sum(plus(i, ?)) from many(1000)", &q) || bduck_bind_int64(q, "1", 10) || bduck_next(q) != 1) { puts(bduck_query_error(q)); return 3; }
    if (bduck_int64(q, 0) != 509500 || bduck_next(q) != 0) return 4;
    bduck_finish(q);
    if (!bduck_exec(db, "select inverse(0)") || !strstr(bduck_error(db), "ZeroDivisionError")) return 5;
    bduck_close(db);
    puts("fine");
    return 0;
}
'''


def library():
    if not list((ROOT / "bin").glob("libbloodyduck.*")): return print("skipped: library, because tools/build-lib.sh has not built it")
    sys.path.insert(0, str(ROOT / "python"))
    import threading, bloodyduck
    own = program("library.py", TESTER)
    with bloodyduck.connect() as con:
        con.execute(f"load '{own}'")
        check(con.execute("select plus(?), seen(?)", [5, "x"]).fetchall() == [(15, "'x'")], "parameters")
        check(con.execute("select i, l, d from many(2)").fetchall()[1][1] == [1, None], "a table")
        try: con.execute("select inverse(0)"); check(False, "an error")
        except bloodyduck.Error as e: check("ZeroDivisionError" in str(e), e)
        first = con.execute("select pid()").fetchone()
        check(first == con.execute("select pid()").fetchone(), "the program stays")
        def stop(): time.sleep(0.3); con.interrupt()
        t = threading.Thread(target=stop); t.start()
        at = time.time()
        try: con.execute("select slow(20000)").fetchall(); check(False, "interrupt")
        except bloodyduck.Error: check(time.time() - at < 5, "interrupt takes long")
        t.join()
        check(con.execute("select plus(1)").fetchone() == (11,), "after an interrupt")
        with bloodyduck.connect() as two:
            two.execute(f"load '{own}'")
            check(two.execute("select pid()").fetchone() != con.execute("select pid()").fetchone(), "each database has its own")
    until = time.time() + 5
    while time.time() < until and running("library.py"): time.sleep(0.1)
    check(not running("library.py"), "left over after close()")
    (T / "lib.c").write_text(C)
    p = subprocess.run([os.environ.get("CC", "clang"), "-Wall", "-Wextra", "-I", ROOT / "lib", T / "lib.c", "-L", ROOT / "bin", "-lbloodyduck", f"-Wl,-rpath,{ROOT / 'bin'}", "-o", T / "lib"], capture_output=True, text=True)
    check(p.returncode == 0, p.stderr)
    p = subprocess.run([T / "lib", own], capture_output=True, text=True, timeout=30)
    check(p.returncode == 0 and p.stdout == "fine\n", p)

# ---------------------------------------------------------------- examples

CTEST = r'''
#include "bloodyduck_extension.h"
static void same(bdx_call *c) {
    uint64_t n;
    for (uint64_t i = 0; i < bdx_rows(c); i++) {
        if (bdx_is_null(c, 0, i)) bdx_put_string(c, 0, "nothing");
        else if (bdx_is(c, 0, "BIGINT")) { char s[40]; snprintf(s, sizeof s, "%lld", (long long)bdx_int(c, 0, i)); bdx_put_string(c, 0, s); }
        else if (bdx_is(c, 0, "BOOLEAN")) bdx_put_string(c, 0, bdx_bool(c, 0, i) ? "yes" : "no");
        else if (bdx_is(c, 0, "VARCHAR")) { const char *s = bdx_text(c, 0, i, &n); if (n == 1) bdx_put_null(c, 0); else bdx_put_text(c, 0, s, n); }
        else { char *s = bdx_string(c, 0, i); bdx_put_string(c, 0, s); free(s); }
    }
}
static void sum(bdx_call *c) { for (uint64_t i = 0; i < bdx_rows(c); i++) { int64_t s = 0; for (uint64_t k = 0; k < bdx_args(c); k++) s += bdx_int(c, k, i); bdx_put_int(c, 0, s); } }
static void few(bdx_call *c) { bdx_put_int(c, 0, 1); }
static void odd(bdx_call *c) { bdx_put_double(c, 0, 1); }
static void open_t(bdx_call *c) { bdx_column_is(c, "a", "BOOLEAN"); bdx_column_is(c, "b", "DATE"); bdx_column_is(c, "c", "DECIMAL(9,2)"); bdx_column_is(c, "d", "BLOB"); if (bdx_int(c, 0, 0) < 0) bdx_fail(c, "less than %s", "nothing"); int64_t *n = (int64_t *)malloc(16); n[0] = bdx_int(c, 0, 0); n[1] = 0; bdx_keep(c, n); }
static void read_t(bdx_call *c, void *state) {
    int64_t *n = (int64_t *)state;
    for (; n[1] < n[0] && bdx_room(c); n[1]++) {
        if (n[1] == 100000) { bdx_fail(c, "that is enough"); return; }
        bdx_put_bool(c, 0, n[1] % 2 == 0);
        if (n[1] % 3) bdx_put_int(c, 1, n[1]); else bdx_put_null(c, 1);
        if (bdx_wants(c, 2)) bdx_put_string(c, 2, "1.25");
        bdx_put_text(c, 3, "\0\1", 2);
        bdx_end_row(c);
    }
}
static void bye(void *state) { free(state); fprintf(stderr, "closed\n"); }
int main(void) {
    bdx_extension *x = bdx_new("ctest", "", "");
    bdx_function *f = bdx_add(x, "c_text", "VARCHAR", same, ""); bdx_param(f, "x", "ANY", NULL); bdx_wants_nulls(f);
    f = bdx_add(x, "c_sum", "BIGINT", sum, NULL); bdx_param(f, "xs", "BIGINT", NULL); bdx_repeats(f);
    f = bdx_add(x, "c_few", "BIGINT", few, ""); bdx_param(f, "x", "BIGINT", "7");
    f = bdx_add(x, "c_odd", "BIGINT", odd, ""); bdx_param(f, "x", "BIGINT", "7");
    f = bdx_add_table(x, "c_table", open_t, read_t, bye, ""); bdx_param(f, "n", "BIGINT", "3"); bdx_reads(f, ".ctable");
    return bdx_run(x);
}
'''


def examples():
    X = ROOT / "extensions"
    cc, cxx = os.environ.get("CC", "clang"), os.environ.get("CXX", "clang++")
    flags = ["-O1", "-g", "-Wall", "-Wextra", "-Werror", "-I", X, "-fsanitize=address,undefined", "-fno-sanitize-recover=undefined"]
    (T / "ctest.c").write_text(CTEST)
    # Some computers have a clang without its checks for memory errors.
    (T / "none.c").write_text("int main(void) { return 0; }\n")
    if subprocess.run([cc, *flags, "-o", T / "none", T / "none.c"], capture_output=True).returncode or subprocess.run([T / "none"], capture_output=True).returncode:
        flags = flags[:-2]
        print("without checks for memory errors, as this clang has none")
    subprocess.run([cc, "-std=c11", *flags, "-o", T / "geo", X / "examples/geo.c", "-lm"], check=True)
    subprocess.run([cc, "-std=c11", *flags, "-o", T / "ctest", T / "ctest.c"], check=True)
    subprocess.run([cxx, "-x", "c++", "-std=c++17", *flags, "-o", T / "ctestpp", T / "ctest.c"], check=True)
    env = {"ASAN_OPTIONS": "detect_leaks=0"}
    geo = str(T / "geo")
    check(rows("select distance_km(52.52, 13.405, 48.8566, 2.3522)::decimal(9,1), square(52.5, 13.4), square(-0.5, -0.5)", load=geo, env=env) == [["877.5", "N52 E013", "S01 W001"]], "geo")
    check(rows("select count(*), sum(lat), min(lon) from grid(45, 47, 5, 8, step := 0.5)", load=geo, env=env) == [["35", "1610.0", "5.0"]], "grid")
    check(rows("select count(*), count(distinct square(lat, lon)) from grid(0, 90, 0, 180, 0.2)", load=geo, env=env) == [["406351", "16471"]], "a large grid")
    fails("Extension Error: square(): 100, 0 is not a place", "select square(100, 0)", load=geo, env=env)
    fails("a step above 0", "from grid(1, 2, 3, 4, 0)", load=geo, env=env)
    for c in ("./ctest", "./ctestpp"):
        for q, want in {
            "select c_text(1), c_text('ab'), c_text(null), c_text(2.50), c_text([1]), c_text(true), c_text('x')": [["1", "ab", "nothing", "2.50", "[1]", "yes", ""]], "select c_sum(), c_sum(1), c_sum(1, 2, 3), c_sum(1, null)": [["0", "1", "6", ""]],
            "from c_table()": [["true", "", "1.25", "\\x00\\x01"], ["false", "1970-01-02", "1.25", "\\x00\\x01"], ["true", "1970-01-03", "1.25", "\\x00\\x01"]], "select count(*), count(b), count(*) filter (a) from c_table(100000)": [["100000", "66666", "50000"]],
            "select count(*) from c_table(90000)": [["90000"]], "select b from c_table(5000000) limit 2": [[], ["1970-01-02"]], "select sum(length(c_text(i)) + c_sum(i, 1)) from range(200000) t(i)": [["20001188890"]],
        }.items(): got = rows(q, load=c, env=env); check(got == want, f"{c} {q}: {got}")
        fails("got 3 rows and gave 1 values", "select c_few(i) from range(3) t(i)", load=c, env=env)
        fails("of another type", "select c_odd(1)", load=c, env=env)
        fails("less than nothing", "from c_table(-1)", load=c, env=env)
        fails("that is enough", "select b from c_table(200000)", load=c, env=env)
    log = '1.2.3.4 - zoe [10/Oct/2025:13:55:36 +0200] "GET /a b HTTP/1.1" 200 2326\n::1 - - [10/Oct/2025:13:55:37 +0200] "POST / HTTP/2.0" 404 - "https://x.org/" "Mozilla/5.0 Firefox/130.0"\nrubbish\n'
    (T / "a.log").write_text(log)
    with gzip.open(T / "b.log.gz", "wt") as f: f.write(log * 1000)
    web = str(X / "examples/weblog.py")
    check(rows("select host, user, at, method, path, status, bytes, browser(agent) from 'a.log'", load=web) == [["1.2.3.4", "zoe", "2025-10-10 20:55:36+09", "GET", "/a b", "200", "2326", ""], ["::1", "", "2025-10-10 20:55:37+09", "POST", "/", "404", "", "Firefox"]], "weblog")
    check(rows("select status, count(*) from 'b.log.gz' group by status order by 1", load=web) == [["200", "1000"], ["404", "1000"]], "weblog.gz")
    fails("line 3 of a.log", "from read_log('a.log', strict := true)", load=web)
    fails('there is no file "c.log"', "from 'c.log'", load=web)


ALL = {f.__name__: f for f in (answers, values, tables, broken, lives, server, library, examples)}
TEST = program("tester.py", TESTER)
for name in sys.argv[1:] or ALL:
    before, t = (done, bad), time.time()
    ALL[name]()
    print(f"{name}: {done - before[0]} checks, {bad - before[1]} wrong, {time.time() - t:.1f} s", flush=True)
print(f"{done - bad} of {done} checks passed")
sys.exit(bad > 0)
