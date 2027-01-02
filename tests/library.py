#!/usr/bin/env python3
"""Tests BloodyDuck as a library: tests/library.c, and the Python package. Needs tools/build-lib.sh first.

library.py              all of these, or several: library.py c package
library.py c            the C program
library.py package      what the package promises, Ctrl-C, forks and threads
library.py values N S   N random Python values as parameters, from seed S, which have to come back as they were
library.py tables       DataFrames and other tables of the program, once more as if there were no pyarrow
library.py outside      every query of tests/sql that reads, over the same tables as Arrow arrays of all layouts
library.py sql          every query of tests/sql, against what the program prints. With pyarrow and pandas, also through them
"""
import datetime, decimal, gc, json, math, os, pathlib, random, re, signal, subprocess, sys, tempfile, threading, time
from concurrent.futures import ThreadPoolExecutor
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "python"))
import bloodyduck

if "WITHOUT" in os.environ: sys.modules[os.environ["WITHOUT"]] = None
try: import pyarrow
except ImportError: pyarrow = None
try: import pandas
except ImportError: pandas = None
try: import numpy
except ImportError: numpy = None
try: import polars
except ImportError: polars = None
D, T, Clock, Span, Dec = datetime.date, datetime.datetime, datetime.time, datetime.timedelta, decimal.Decimal
UTC = datetime.timezone.utc
done, bad = 0, 0

def check(ok, what):
    global done, bad
    done += 1
    if not ok:
        bad += 1
        if bad < 20: print("wrong:", what)

def refused(kind, words, f, *args):
    try: f(*args)
    except kind as e: check(words in str(e), f"{words!r} is not in {e}")
    except Exception as e: check(False, f"{type(e).__name__} instead of {kind.__name__}: {e}")
    else: check(False, f"{args} is not refused")

# ---- C

def c():
    with tempfile.TemporaryDirectory() as t:
        subprocess.run([os.environ.get("CC", "clang"), "-std=gnu11", "-Wall", "-Wextra", "-Werror", "-I", ROOT / "lib", ROOT / "tests/library.c", "-L", ROOT / "bin", "-lbloodyduck", f"-Wl,-rpath,{ROOT / 'bin'}", "-lpthread", "-o", f"{t}/test"], check=True)
        p = subprocess.run([f"{t}/test", t], capture_output=True, text=True, timeout=100)
        print("C:", (p.stdout + p.stderr).strip())
        check(p.returncode == 0, "the C program")
        # The header is for C++ too.
        (pathlib.Path(t) / "a.cc").write_text('#include "bloodyduck.h"\nint main() { bduck *db; return bduck_open(nullptr, 0, &db); }\n')
        check(subprocess.run([os.environ.get("CXX", "clang++"), "-Wall", "-Wextra", "-Werror", "-fsyntax-only", "-I", ROOT / "lib", f"{t}/a.cc"]).returncode == 0, "the header in C++")

# ---- Package

def package():
    E = bloodyduck
    with tempfile.TemporaryDirectory() as t:
        path = pathlib.Path(t) / "é b.db"
        with E.connect(path) as con:
            con.execute("create table birds (id int, name varchar, day date)")
            cur = con.executemany("insert into birds values (?, ?, ?)", [(i, f"b{i}", D(2026, 1, 1 + i)) for i in range(5)])
            check(cur.rowcount == 5, "executemany says how many")
            con.executemany("insert into birds values ($i, $n, null)", [{"i": 9, "n": None}])
            cur = con.execute("select * from birds order by id")
            check(cur.columns == ["id", "name", "day"] and cur.types == ["BIGINT", "VARCHAR", "DATE"], "columns")
            check(cur.description[1][:2] == ("name", "VARCHAR") and len(cur.description[1]) == 7 and cur.rowcount == -1, "description")
            check(cur.fetchone() == (0, "b0", D(2026, 1, 1)) and cur.fetchmany(2) == [(1, "b1", D(2026, 1, 2)), (2, "b2", D(2026, 1, 3))] and len(cur.fetchmany()) == 1, "fetching")
            check([r[0] for r in cur] == [4, 9] and cur.fetchone() is None and cur.fetchall() == [], "the rest")
            check(con.execute("delete from birds where id > ?", [3]).rowcount == 2, "rowcount")
            # Keys
            con.execute("create table keyed (id int primary key, n int)")
            con.executemany("insert into keyed values (?, ?) on conflict (id) do update set n = keyed.n + excluded.n", [(1, 1), (2, 1), (1, 5)])
            check(con.execute("from keyed order by id").fetchall() == [(1, 6), (2, 1)], "ON CONFLICT with values")
            refused(E.IntegrityError, "uplicate key", con.execute, "insert into keyed values (?, 0)", [2])
            refused(E.IntegrityError, "", con.execute, "insert into keyed values (?, 0)", [None])
            check(con.execute("merge into keyed using (select ? as id) x on keyed.id = x.id when matched then delete when not matched then insert values (x.id, ?) returning merge_action, keyed.id", [2, 0]).fetchall() == [("DELETE", 2)], "MERGE with values")
            check(con.execute("create table e (a int)").description is None and con.execute("from e").fetchall() == [], "no rows")
            # Transactions
            try:
                with con.transaction():
                    con.execute("delete from birds")
                    raise KeyError
            except KeyError: pass
            check(con.execute("select count(*) from birds").fetchone() == (4,), "taken back")
            with con.transaction() as same: same.execute("insert into birds values (7, 'x', null)")
            con.commit(); con.rollback()
            con.begin(); con.execute("delete from birds"); con.rollback()
            con.begin(); refused(E.Error, "nope", con.execute, "from nope"); refused(E.Error, "aborted", con.execute, "select 1"); con.rollback()
            check(con.execute("select count(*) from birds").fetchone() == (5,), "kept")
            try: con.executemany("insert into birds values (?, 'y', null)", [(1,), ("no number",)])
            except E.DataError: pass
            check(con.execute("select count(*) from birds where name = 'y'").fetchone() == (0,), "executemany is all or nothing")
            # Two results at the same time, and one that is not read to its end
            a, b = con.execute("select range from range(1000000)"), con.execute("select range * 2 from range(1000000)")
            check(all(x[0] * 2 == y[0] for x, y in zip(a, b)), "side by side")
            for _ in range(20): con.execute("select * from range(100000000000)").fetchone()
            # What is left of a result is kept when another query comes, but only up to a limit.
            cur = con.execute("select * from range(100000000000)"); cur.fetchone()
            check(con.execute("select 5").fetchone() == (5,), "another query")
            refused(E.OperationalError, "not read yet", cur.fetchall)
            cur = con.cursor()
            for i in range(3): check(cur.execute("select ? + 1", [i]).fetchone() == (i + 1,), "the same SQL again")
            with E.connect(path) as two: check(two.execute("select count(*) from birds").fetchone() == con.execute("select count(*) from birds").fetchone(), "open twice")
        refused(E.InterfaceError, "closed", con.execute, "select 1")
        with E.connect(path, read_only=True) as con, E.connect(str(path), read_only=True) as two:
            check(con.execute("select count(*) from birds").fetchone() == two.execute("select count(*) from birds").fetchone() == (5,), "two readers")
            refused(E.Error, "", con.execute, "delete from birds")
        refused(E.OperationalError, "", E.connect, "/no/such/folder/a.db", True)
        con = E.connect(path); con.execute("begin; delete from birds"); del con; gc.collect()
        with E.connect(path) as con: check(con.execute("select count(*) from birds").fetchone() == (5,), "rolled back at the end")

    con = E.connect()
    refused(E.ProgrammingError, "Parser Error", con.execute, "selec 1")
    refused(E.ProgrammingError, "no value for 2", con.execute, "select ? + ?", [1])
    refused(E.ProgrammingError, "does not have 2", con.execute, "select ?", [1, 2])
    refused(E.ProgrammingError, "no value for b", con.execute, "select $a + $b", {"a": 1})
    refused(E.InterfaceError, "a list or a dict", con.execute, "select ?", "x")
    refused(E.InterfaceError, "a list or a dict", con.execute, "select ?", 5)
    refused(E.InterfaceError, "text", con.execute, 5)
    refused(E.ProgrammingError, "zero", con.execute, "select '\0'")
    refused(E.ProgrammingError, "view", con.execute, "create view v as select ?", [1])
    refused(E.DataError, "38", con.execute, "select ?", [10**38])
    check(con.execute("select ?, typeof(?), ?", [1 << 63, -(1 << 63) - 1, [5, 2**100]]).fetchone() == (Dec(1 << 63), "DECIMAL(19,0)", [Dec(5), Dec(2**100)]), "whole numbers beyond a BIGINT")
    refused(E.DataError, "complex", con.execute, "select ?", [1j])
    refused(E.DataError, "both", con.execute, "select ?", [[1, b"x"]])
    refused(E.DataError, "time zone and without a date", con.execute, "select ?", [datetime.time(1, tzinfo=datetime.timezone.utc)])
    refused(E.DataError, "NULL", con.execute, "select ?", [{None: 1, 2: 3}])
    refused(E.DataError, "38", con.execute, "select ?", [Dec("12345678901234567890.1234567890123456789")])
    refused(E.DataError, "both", con.execute, "select ?", [[1, "a"]])
    refused(E.DataError, "", con.execute, "select cast(? as int)", ["x"])
    refused(E.InterfaceError, "nothing was run", con.cursor().fetchall)
    refused(OverflowError, "9999", lambda: con.execute("select date '20000-01-01'").fetchall())
    check(con.execute("select $1, $1, ?", [3]).fetchone() == (3, 3, 3), "a value used twice")
    check(con.execute("select count(*) from range(?) limit ?", [10, 1]).fetchone() == (10,), "parameters of functions")
    check(con.execute("select x from (values (1), (2), (3)) t(x) where x in (?, ?) order by 1", [3, 1]).fetchall() == [(1,), (3,)], "IN")
    check(con.execute("select list_contains(?, 2)", [[1, 2]]).fetchone() == (True,), "a list")
    utc = datetime.timezone(datetime.timedelta(hours=2))
    for zone, hour in (("UTC", 10), ("America/New_York", 5), ("Asia/Kolkata", 15)):
        con.execute(f"set timezone = '{zone}'")
        got = con.execute("select $1, typeof($1), [$1]", [T(2026, 1, 1, 12, tzinfo=utc)]).fetchone()
        check(got[0] == T(2026, 1, 1, 12, tzinfo=utc) and got[0].hour == hour and str(got[0].tzinfo) == zone and got[1:] == ("TIMESTAMP WITH TIME ZONE", [got[0]]), f"a time zone: {got}")
    check(con.execute("select interval '1 month 2 days', map([1], ['a']), map([[1]], ['a']), '\\x00a'::blob, time '01:02:03'").fetchone() == (Span(32), {1: "a"}, [([1], "a")], b"\0a", datetime.time(1, 2, 3)), "types that only Python has other names for")
    refused(OverflowError, "24:00:00", lambda: con.execute("select time '24:00:00'").fetchall())
    check(con.execute("select 1; select 2 as b").columns == ["b"], "the last statement")
    check(con.execute("select {'a': 1, 'a b': [date '2026-01-01', null]}, row(1, 'x')").fetchone() == ({"a": 1, "a b": [D(2026, 1, 1), None]}, {"1": 1, "2": "x"}), "structs")

    # Threads share a database.
    con.execute("create table n (a int)")
    def work(k):
        for i in range(100): con.execute("insert into n values (?)", [k * 100 + i])
        try: con.execute(f"from none{k}")
        except E.Error as e: check(f"none{k}" in str(e), "every thread has its own error")
    ts = [threading.Thread(target=work, args=(k,)) for k in range(8)]
    for x in ts: x.start()
    for x in ts: x.join()
    check(con.execute("select count(distinct a) from n").fetchone() == (800,), "threads")
    LONG = "select count(*) from range(3000000) a, range(3000000) b where a.range + b.range = -1"
    timer = threading.Timer(0.2, con.interrupt); timer.start()
    refused(E.OperationalError, "Interrupted", con.execute, LONG)

    # Ctrl-C stops a query, and the database goes on. Python's own way of noticing signals still works.
    code = f"""if True:
        import sys, os, signal; sys.path.insert(0, {str(ROOT / 'python')!r})
        import bloodyduck
        # A shell starts what runs in the background with Ctrl-C turned off. The alarm ends this if it does not work.
        signal.signal(signal.SIGINT, signal.default_int_handler); signal.alarm(20)
        r, w = os.pipe(); os.set_blocking(w, False); signal.set_wakeup_fd(w)
        con = bloodyduck.connect(); print("go", flush=True)
        for _ in range(2):
            try: con.execute({LONG!r}).fetchall(); print("no")
            except KeyboardInterrupt: print("stopped", con.execute("select 42").fetchone(), len(os.read(r, 9)), signal.set_wakeup_fd(w) == w, flush=True)
    """
    p = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE, text=True)
    check(p.stdout.readline() == "go\n", "the program starts")
    t = time.time()
    for _ in range(2):
        time.sleep(0.5); p.send_signal(signal.SIGINT)
        got = p.stdout.readline()
        check(got == "stopped (42,) 1 True\n", f"Ctrl-C: {got}")
    check(p.wait(30) == 0 and time.time() - t < 6, "Ctrl-C is quick")

    # A process that is split off cannot use the database, and does not harm it.
    if hasattr(os, "fork"):
        import warnings
        warnings.simplefilter("ignore", DeprecationWarning)
        cur = con.execute("select * from range(3000000)")
        pid = os.fork()
        if pid == 0:
            code = 1
            try: con.execute("select 1")
            except E.InterfaceError: code = 0 if E.connect().execute("select 7").fetchone() == (7,) else 2
            del cur, con; gc.collect()
            os._exit(code)
        check(os.waitpid(pid, 0)[1] == 0, "a fork")
        check(len(cur.fetchall()) == 3000000, "after a fork")

    # Nothing is left in memory.
    import resource
    def use():
        for _ in range(30): con.execute("select range, 'x' || range, [range] from range(100000)").fetchmany(10)
        for _ in range(30): list(con.execute("select range, 'x' || range from range(100000)")._batches())
        gc.collect()
        return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1 if sys.platform == "linux" else 1024)
    use(); before = use(); use(); after = use()
    check(after - before < 60000, f"memory grew by {(after - before) / 1024:.0f} MB")

    if pyarrow:
        q = "select range as i, 'x' || range as s, [range, null] as l, {'a': range / 2} as t from range(300000)"
        t = con.execute(q).arrow()
        t.validate(full=True)
        check(t.num_rows == 300000 and t.column_names == ["i", "s", "l", "t"] and t["l"][7].as_py() == [7, None], "arrow()")
        cur = con.execute(q); r = pyarrow.RecordBatchReader.from_stream(cur)
        refused(E.InterfaceError, "nothing was run", cur.fetchall)
        check(sum(b.num_rows for b in r) == 300000, "a stream")
        check(pyarrow.schema(con.execute(q)).names == ["i", "s", "l", "t"], "a schema")
        for _ in range(5): con.execute(q).__arrow_c_stream__(); con.execute(q).__arrow_c_schema__()
        gc.collect()
        check(not bloodyduck._library._kept, "capsules that nobody opens are freed")
        e = E.connect(); t = pyarrow.RecordBatchReader.from_stream(e.execute("select range from range(500000)")); e.close(); del e, t; gc.collect()
    if pandas:
        df = con.execute("select range as i, nullif(range, 1) as n, range / 2 as x, range > 0 as b, date '2026-01-01' + range as d, timestamp '2026-01-01' as t, 'x' as s, 1.25 as c, [range] as l, 1 as i from range(3)").df()
        check([str(x) for x in df.dtypes.iloc[:6]] == ["int64", "float64", "float64", "bool", "datetime64[us]", "datetime64[us]"] and list(df.columns)[-1] == "i" and df.shape == (3, 10), f"df(): {df.dtypes}")
        check(math.isnan(df["n"][1]) and df["c"][0] == 1.25 and df["l"][2] == [2] and df["s"][0] == "x" and df["d"][1] == pandas.Timestamp("2026-01-02"), "values of df()")
        none = con.execute("select 1 as a, 'x' as s, date '2026-01-01' as d where false").df()
        check(none.shape == (0, 3) and str(none.dtypes["a"]) == "int64" and str(none.dtypes["d"]) == "datetime64[us]", "an empty df()")
        check(len(con.execute("select range from range(1000000)").df()) == 1000000, "a long df()")
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            check(pandas.read_sql("select 1 as a", con)["a"][0] == 1, "read_sql")
        check(con.execute("select ?, ?, ?, ?", [pandas.NaT, pandas.NA, pandas.Timestamp("2026-01-02 03:04:05"), df["i"].iloc[2, 0]]).fetchone() == (None, None, T(2026, 1, 2, 3, 4, 5), 2), "values from pandas")

# ---- Values

def text(r):
    return "".join(r.choice("ab'\"\\{}[],: \n\t\r$?é鸭🦆\x01\x7fNULL") for _ in range(r.randrange(8)))

def shape(r, deep=0):
    k = r.randrange(14 if deep < 3 else 11)
    if k < 11: return ("bool", "int", "real", "text", "date", "time", "blob", "clock", "zoned", "span", ("dec", r.randrange(1, r.choice((19, 39)))))[k]
    if k == 11: return ("list", shape(r, deep + 1))
    if k == 12: return ("map", r.choice(("int", "date", "blob", "zoned", "clock")), shape(r, deep + 1))
    names = list(dict.fromkeys(text(r) or "x" for _ in range(r.randrange(1, 4))))
    # Names that differ only in case are the same.
    if len({n.lower() for n in names}) < len(names): names = names[:1]
    return ("struct", [(n, shape(r, deep + 1)) for n in names])

def value(r, s, deep=0):
    if deep and r.random() < 0.15: return None
    if s == "bool": return r.random() < 0.5
    if s == "int": return r.choice((0, 1, -1, 2**63 - 1, -2**63, r.randrange(-2**63, 2**63), r.randrange(1000)))
    if s == "real": return r.choice((0.5, 1e300, 5e-324, -1.7976931348623157e308, math.inf, -math.inf, math.nan, r.random(), r.gauss(0, 1e9)))
    if s == "text": return text(r)
    if s == "date": return D.fromordinal(r.randrange(1, D.max.toordinal() + 1))
    if s == "time": return T.min + datetime.timedelta(days=r.randrange(3652058), microseconds=r.choice((0, 86399999999, r.randrange(86400000000))))
    if s == "zoned": return value(r, "time").replace(year=r.randrange(2, 9999), day=1, tzinfo=r.choice((UTC, datetime.timezone(Span(hours=-7)))))
    if s == "clock": return (T.min + Span(microseconds=r.choice((0, 86399999999, r.randrange(86400000000))))).time()
    if s == "blob": return r.randbytes(r.randrange(9))
    if s == "span": return Span(r.randrange(-9999, 9999), 0, r.choice((0, 1, -1, r.randrange(-86400000000, 86400000000))))
    if s[0] == "map": return {value(r, s[1]): value(r, s[2], deep + 1) for _ in range(r.randrange(4))}
    if s[0] == "dec":
        scale = r.randrange(s[1] + 1)
        return Dec(r.randrange(-10**s[1] + 1, 10**s[1])).scaleb(-scale, decimal.Context(prec=40))
    if s[0] == "list": return [value(r, s[1], deep + 1) for _ in range(r.randrange(4))]
    return {n: value(r, x, deep + 1) for n, x in s[1]}

def alike(a, b, off=0):
    if isinstance(a, float) and isinstance(b, float): return a == b or (math.isnan(a) and math.isnan(b)) or math.isclose(a, b, rel_tol=off)
    if isinstance(a, list): return isinstance(b, list) and len(a) == len(b) and all(alike(x, y, off) for x, y in zip(a, b))
    if isinstance(a, dict): return isinstance(b, dict) and list(a) == list(b) and all(alike(a[k], b[k], off) for k in a)
    # Times in the hour that the clocks show twice are never the same as those of another zone in Python.
    if isinstance(a, T) and isinstance(b, T) and a.tzinfo and b.tzinfo: return a.astimezone(UTC) == b.astimezone(UTC)
    return a == b and (type(a) is type(b) or isinstance(a, Dec))

def from_arrow(v, t):
    """What pyarrow makes of a value as this package does it. `t` is its type in Arrow."""
    if v is None: return None
    if pyarrow.types.is_interval(t): return Span(v.months * 30 + v.days, 0, v.nanoseconds // 1000)
    if pyarrow.types.is_map(t):
        pairs = [(from_arrow(k, t.key_type), from_arrow(x, t.item_type)) for k, x in v]
        return pairs if pyarrow.types.is_nested(t.key_type) else dict(pairs)
    if pyarrow.types.is_list(t) or pyarrow.types.is_large_list(t): return [from_arrow(x, t.value_type) for x in v]
    if pyarrow.types.is_struct(t): return {f.name: from_arrow(v[f.name], f.type) for f in t}
    return v

def fits(v):
    """Whether the numbers of a list have room for one type of DECIMAL."""
    if isinstance(v, dict) and bloodyduck._values.is_struct(v): return all(map(fits, v.values()))
    if not isinstance(v, (list, dict)): return True
    try: t = bloodyduck._values._written(v)[0]
    except bloodyduck._values.Unfit: return False
    def wide(t): return isinstance(t, tuple) and (t[1] > 38 if t[0] == "dec" else any(map(wide, t[1:])) if t[0] in ("list", "map") else any(wide(x) for _, x in t[1]))
    return not wide(t)

def values(n, seed):
    r = random.Random(seed)
    con = bloodyduck.connect()
    for i in range(n):
        vs = [value(r, shape(r)) for _ in range(5)]
        vs = [v if fits(v) else None for v in vs]
        try: got = con.execute("select ?, ?, ?, ?, ?", vs).fetchone()
        except Exception as e: check(False, f"{vs!r}: {type(e).__name__} {e}"); continue
        for a, b in zip(vs, got): check(alike(a, b), f"{a!r} came back as {b!r}")
        if pyarrow and i % 5 == 0:
            t = con.execute("select ?, ?, ?, ?, ?", vs).arrow(); t.validate(full=True)

# ---- SQL

def printed(v, j):
    """Whether a Python value is what the program printed as JSON."""
    if v is None or isinstance(v, bool): return v is j
    if isinstance(v, float): return isinstance(j, (int, float)) and (v == j or (v != v and j != j) or math.isclose(v, j, rel_tol=1e-12))
    if isinstance(v, int): return v == j
    if isinstance(v, bytes): return isinstance(j, str) and re.sub(r"\\x(..)", lambda m: chr(int(m[1], 16)), j).encode("latin-1") == v
    if isinstance(v, Span): return isinstance(j, str) and v == span(j)
    if isinstance(v, T) and v.tzinfo:
        # What the clocks show, and how far they are from UTC, without the seconds that this had long ago.
        s, sign, hours, minutes = re.fullmatch(r"(.*)([+-])(\d\d):?(\d\d)?", j).groups()
        off = Span(hours=int(hours), minutes=int(minutes or 0)) * (1 if sign == "+" else -1)
        return printed(v.replace(tzinfo=None), s) and abs(v.utcoffset() - off) < Span(minutes=1)
    if isinstance(v, (T, Clock)):
        s = v.isoformat(*[" "][:isinstance(v, T)])
        return (s.rstrip("0") if v.microsecond else s) == j
    if isinstance(v, D): return v.isoformat() == j
    if isinstance(v, Dec): return isinstance(j, (str, int, float)) and Dec(str(j)) == v
    if isinstance(v, str):
        if v == j: return True
        try: return plain(json.loads(v, object_pairs_hook=Pairs)) == j
        except ValueError: return False
    # A map of which Python cannot use the keys.
    if isinstance(v, list) and isinstance(j, dict): return len(v) == len(j) and all(printed(x[1], y) for x, y in zip(v, j.values()))
    if isinstance(v, list): return isinstance(j, list) and len(v) == len(j) and all(map(printed, v, j))
    # The fields of a row() have no names in JSON.
    if isinstance(j, list): return len(v) == len(j) and all(map(printed, v.values(), j))
    return isinstance(j, dict) and len(v) == len(j) and all(map(printed, v.values(), j.values()))

def query(job):
    name, setup, q = job
    p = subprocess.run([ROOT / "bin/bloodyduck", "-json", "-c", setup + q], capture_output=True, text=True, timeout=120)
    con = bloodyduck.connect()
    try:
        try: cur = con.execute(setup + q)
        except bloodyduck.Error as e:
            return (None if p.returncode and re.sub(r"byte \d+", "", str(e)) == re.sub(r"byte \d+", "", p.stderr.strip().split("\nThe open transaction")[0]) or (p.returncode and "cannot have parameters" in str(e)) else f"{name}: {e}, and the program: {p.stderr.strip()[:200]}"), 0
        columns = cur.columns
        try: rows = cur.fetchall()
        except bloodyduck.Error as e: return (None if p.returncode else f"{name}: {e}"), 0
        except OverflowError: return None, 1
        if p.returncode: return f"{name}: no error, and the program: {p.stderr.strip()[:200]}", 0
        out, last, dec = p.stdout.strip(), None, json.JSONDecoder(object_pairs_hook=Pairs)
        at = 0
        while at < len(out):
            # JSON with a comma too many is accepted, and printed as it was.
            try: last, at = dec.raw_decode(out, at)
            except ValueError: return None, 1
            while at < len(out) and out[at].isspace(): at += 1
        if not columns: return None, 0
        want = [list(x.pairs) for x in last or []]
        if len(want) != len(rows): return f"{name}: {len(rows)} rows, and the program has {len(want)}", 0
        if rows and [n for n, _ in want[0]] != columns: return f"{name}: columns {columns}", 0
        want = [[plain(v) for _, v in x] for x in want]
        def equal(a, b): return all(all(map(printed, x, y)) for x, y in zip(a, b))
        if not equal(rows, want):
            key = lambda r: re.sub(r"[^\w]", "", str(r))
            if re.search(r"random|now\(|current|today", q): return None, 1
            if "order by" in q or not equal(sorted(rows, key=key), sorted(want, key=lambda r: re.sub(r"[^\w]", "", str(tuple(r))))):
                left = [(x, y) for x, y in zip(rows, want) if not all(map(printed, x, y))][:2]
                return f"{name}: {left}"[:600], 0
        def again():
            nonlocal con
            con.close()
            con = bloodyduck.connect()
            return con.execute(setup + q)
        if pyarrow:
            t = again().arrow()
            # Without ORDER BY the rows come in the order in which the cores are done.
            order = lambda xs: xs if re.search("order by", q, re.I) else sorted(xs, key=str)
            t.validate(full=True)
            if t.num_rows != len(rows): return f"{name}: arrow has {t.num_rows} rows", 0
            for i in range(t.num_columns):
                got = [from_arrow(v, t.column(i).type) for v in t.column(i).to_pylist()]
                # The query ran again, and the last digit of a sum of DOUBLE depends on which core was done first.
                if not re.search(r"random", q) and not all(alike(x[i], y, 1e-12) or x[i] == y for x, y in zip(rows, got)) and not alike(order([x[i] for x in rows]), order(got), 1e-12): return f"{name}: arrow has another column {i}", 0
        if pandas:
            df = again().df()
            if df.shape != (len(rows), len(columns)): return f"{name}: df has the shape {df.shape}", 0
            for i in range(len(columns)):
                if df.dtypes.iloc[i] != "float64" or re.search(r"random", q): continue
                close = lambda xs, ys: all(x == y or (x != x and y != y) or math.isclose(x, y, rel_tol=1e-12, abs_tol=1e-12) for x, y in zip(xs, ys))
                want, got = [math.nan if x[i] is None else float(x[i]) for x in rows], df.iloc[:, i].tolist()
                key = lambda x: (x != x, x)
                if not close(want, got) and not close(sorted(want, key=key), sorted(got, key=key)): return f"{name}: df has another column {i}", 0
        return None, 0
    except Exception as e: return f"{name}: {type(e).__name__} {e}", 0
    finally: con.close()

def span(s):
    """An INTERVAL as SQL writes it."""
    days = sum(int(n) * {"y": 360, "m": 30, "d": 1}[unit] for n, unit in re.findall(r"(-?\d+) ([ymd])", s))
    t = re.search(r"(-?)(\d+):(\d\d):(\d\d)(?:\.(\d+))?$", s)
    if not t: return Span(days)
    us = (int(t[2]) * 3600 + int(t[3]) * 60 + int(t[4])) * 1000000 + int((t[5] or "0").ljust(6, "0"))
    return Span(days, 0, -us if t[1] else us)

class Pairs:
    def __init__(self, pairs): self.pairs = pairs

def plain(v):
    if isinstance(v, Pairs): return dict((f"{k}\0{i}", plain(x)) for i, (k, x) in enumerate(v.pairs))
    return [plain(x) for x in v] if isinstance(v, list) else v

def all_queries():
    jobs = []
    for f in sorted((ROOT / "tests/sql").glob("*.sql")):
        setup, *queries = f.read_text().split("-- check\n")
        for i, q in enumerate(x for part in queries for x in re.split(r";[^;\n]*(?:\n|$)", part.strip() + "\n") if x.strip()):
            jobs.append((f"{f.stem}#{i + 1}", setup, q))
    return jobs

def sql():
    with ThreadPoolExecutor(4) as pool: got = list(pool.map(query, all_queries()))
    for problem, _ in got: check(problem is None, problem)
    print(f"SQL: {sum(p is None for p, _ in got)} of {len(got)} queries give what the program prints, {sum(s for _, s in got)} of them have no fixed answer")

# ---- Tables from outside

def other_layout(x, r):
    """The same Arrow array in another of the many layouts, starting at an odd place, or None if there is no other."""
    t, k = x.type, r.randrange(1, 12)
    x = pyarrow.concat_arrays([x[:k], x])[min(k, len(x)):]
    if pyarrow.types.is_large_string(t) or pyarrow.types.is_string(t):
        how = r.randrange(5)
        if how == 0: return x.dictionary_encode()
        if how == 1 and len(x):
            # A dictionary with a word that is there twice, one that nobody uses, and one that is null.
            d = x.dictionary_encode()
            n = len(d.dictionary)
            codes = [None if c is None and i % 2 else n if c is None else c if i % 3 else c + n + 1 for i, c in enumerate(d.indices.to_pylist())]
            return pyarrow.DictionaryArray.from_arrays(pyarrow.array(codes, r.choice([pyarrow.int8(), pyarrow.uint16(), pyarrow.int64()]) if n < 60 else pyarrow.int32()), pyarrow.concat_arrays([d.dictionary, pyarrow.nulls(1, t), d.dictionary]))
        return x.cast([pyarrow.string(), pyarrow.string_view(), pyarrow.large_string()][how - 2])
    if pyarrow.types.is_int64(t):
        for small in r.sample([pyarrow.int8(), pyarrow.uint8(), pyarrow.int16(), pyarrow.uint16(), pyarrow.int32(), pyarrow.uint32(), pyarrow.uint64()], 7):
            try: return x.cast(small)
            except pyarrow.ArrowInvalid: pass
    if pyarrow.types.is_timestamp(t):
        for unit in r.sample("s ms us ns".split(), 4):
            try: return x.cast(pyarrow.timestamp(unit, t.tz and r.choice(["UTC", "Asia/Kolkata"])))
            except pyarrow.ArrowInvalid: pass
    if pyarrow.types.is_time64(t):
        for small in r.sample([pyarrow.time32("s"), pyarrow.time32("ms"), pyarrow.time64("us"), pyarrow.time64("ns")], 4):
            try: return x.cast(small)
            except pyarrow.ArrowInvalid: pass
    if pyarrow.types.is_binary(t): return r.choice([lambda: x, x.dictionary_encode, lambda: x.cast(pyarrow.large_binary()), lambda: x.cast(pyarrow.binary_view())])()
    if pyarrow.types.is_date32(t) and r.random() < .5: return x.cast(pyarrow.date64())
    if pyarrow.types.is_decimal(t): return x.cast(r.choice([pyarrow.decimal256, pyarrow.decimal128])(t.precision, t.scale))
    if pyarrow.types.is_large_list(t) and r.random() < .5: return x.cast(pyarrow.list_(t.value_type))
    return x

def shuffled(t, r):
    """The same table, with other layouts and in batches of all sizes."""
    if not t.num_rows: return t
    cuts = sorted(r.sample(range(t.num_rows + 1), min(r.choice([0, 0, 1, 5]), t.num_rows)))
    whole = [other_layout(c.combine_chunks() if c.num_chunks != 1 else c.chunk(0), r) for c in t.columns]
    return pyarrow.concat_tables([pyarrow.table([w[a:b] for w in whole], names=t.column_names) for a, b in zip([0, *cuts], [*cuts, t.num_rows])])

def same_outside(q):
    """Whether a query reads only what an outside table has too: no keys and no row numbers, and nothing can change it."""
    if not re.match(r"\s*(--.*\n\s*)*(select|from|with|describe|summarize|\()", q, re.I): return False
    if re.search(r"random|now\(|current|today|uuid|duckdb_tables|_type from info|is_nullable|^describe t$", q, re.I): return False
    if re.search(r"\browid\b|duckdb_sequences|constraint|column_default|duckdb_indexes|\bkey from \(describe|\bpk\b", q, re.I): return False
    return not re.match(r"\s*(--.*\n\s*)*with\b.*\b(insert\s+(or\s+\w+\s+)?into|update\s+\w+\s+set|delete\s+from|merge\s+into)\b", q, re.I | re.S)

def query_outside(job):
    """A query of tests/sql has to give the same if its tables come from outside."""
    name, setup, q = job
    a, b = bloodyduck.connect(), bloodyduck.connect()
    try:
        # A table from outside has only a name, and is in no schema.
        if not same_outside(q) or re.search(r"^\s*(create schema|attach)\b", setup + "\n" + q, re.I | re.M): return None, 0
        r = random.Random(name)
        try:
            a.execute(setup)
            for s in re.findall(r"^set [^;]*;", setup, re.I | re.M): b.execute(s)
            for (t, *_,) in a.execute("show tables").fetchall():
                cur = a.execute(f'from "{t}"')
                # Arrow has no JSON, and no name for what a query without a type gives.
                if "JSON" in str(cur.types): return None, 0
                b.register(t, shuffled(cur.arrow(), r))
            for s in re.findall(r"\bcreate (?:function|macro|sequence) [^;]*;", setup, re.I): b.execute(s)  # They look into the tables, so they come last.
        except bloodyduck.Error as e: return f"{name}: the setup: {e}", 0
        def run(con):
            try: cur = con.execute(q); return cur.columns, cur.types, [list(row) for row in cur.fetchall()]
            except bloodyduck.Error as e: return re.sub(r"[-\d]+", "", str(e))  # Which row it is depends on the cores.
            except OverflowError: return "too large for Python"
        x, y = run(a), run(b)
        if isinstance(x, str) or isinstance(y, str): return None if x == y else f"{name}: {x} | {y}"[:600], 0
        if x[:2] != y[:2]: return f"{name}: {x[:2]} | {y[:2]}", 0
        key = lambda v: re.sub(r"\d+\.\d+(e.\d+)?", "0", str(v))
        same = len(x[2]) == len(y[2]) and (alike(x[2], y[2], 1e-9) or alike(sorted(x[2], key=key), sorted(y[2], key=key), 1e-9))
        return None if same else f"{name}: {x[2][:3]} | {y[2][:3]}"[:600], 1
    except Exception as e: return f"{name}: {type(e).__name__} {e}", 0
    finally: a.close(); b.close()

def tables():
    E, con = bloodyduck, bloodyduck.connect()
    def rows(x, sql="from x"):
        cur = con.execute(sql); return cur.types, cur.fetchall()
    more = {"raw": [b"\0x", None, bytearray(b"y")], "at": [Clock(1, 2, 3, 4), None, Clock()], "when": [T(2026, 7, 1, tzinfo=UTC), None, T(1, 2, 3, tzinfo=datetime.timezone(Span(hours=2)))],
            "lasts": [Span(1, 2, 3), None, -Span(0, 0, 1)], "map": [{1: ["a"], 2: None}, None, {}], "keys": [{(1, 2): 3}, None, {}], "in": [{"a": [{b"k": Span(1)}]}, None, {"a": [None, {}]}]}
    con.register("more", more)
    cur = con.execute("from more"); types, got = cur.types, cur.fetchall()
    check(types == ["BLOB", "TIME", "TIMESTAMP WITH TIME ZONE", "INTERVAL", "MAP(BIGINT, VARCHAR[])", "MAP(BIGINT[], BIGINT)", "STRUCT(a MAP(BLOB, INTERVAL)[])"], f"more types of a dict: {types}")
    want = [*zip(*more.values())]
    want[0], want[2] = (*want[0][:5], [([1, 2], 3)], want[0][6]), (*want[2][:5], [], want[2][6])
    con.unregister("more")
    check(alike([list(x) for x in got], [[bytes(v) if isinstance(v, bytearray) else v for v in x] for x in want]), f"more of a dict: {[(a, b) for x, y in zip(got, want) for a, b in zip(x, y) if not alike(a, b)]}")
    d = {"a": [1, 2, None], "b": ["x", None, "é"], "c": [[1, 2], None, []], "d": [{"x": D(2026, 1, 1)}, None, {"x": None}], "e": [0.5, 1, None],
         "f": [Dec("1.5"), None, 2], "g": [T(2026, 1, 1, 12), None, D(1969, 12, 31)], "h": [True, None, False], "i": [None] * 3}
    con.register("d", d)
    types, got = con.execute("from d").types, con.execute("from d").fetchall()
    check(types == ["BIGINT", "VARCHAR", "BIGINT[]", "STRUCT(x DATE)", "DOUBLE", "DECIMAL(20,1)", "TIMESTAMP", "BOOLEAN", "BIGINT"], f"types of a dict: {types}")
    check(got == [(1, "x", [1, 2], {"x": D(2026, 1, 1)}, 0.5, Dec("1.5"), T(2026, 1, 1, 12), True, None), (2, None, None, None, 1.0, None, None, None, None), (None, "é", [], {"x": None}, None, Dec("2.0"), T(1969, 12, 31), False, None)], f"a dict: {got}")
    check(con.execute("select count(*), sum(a) from D").fetchone() == (3, 3), "the case of the name")
    # What says no
    refused(E.DataError, "the type list is not a table", con.register, "x", [1, 2])
    refused(E.DataError, "at least one column", con.register, "x", {})
    refused(E.DataError, 'column "b" has 1 rows', con.register, "x", {"a": [1, 2], "b": [1]})
    refused(E.DataError, 'column "a"', con.register, "x", {"a": [1, "x"]})
    refused(E.DataError, "38", con.register, "x", {"a": [1, 10**38]})
    con.register("x", {"a": [1, 2**63, None, -2**100], "b": [-2**63, 2**63 - 1, 0, None]})
    check(con.execute("select *, typeof(a), typeof(b) from x").fetchall()[3] == (Dec(-2**100), None, "DECIMAL(31,0)", "BIGINT"), "whole numbers beyond a BIGINT in a dict")
    con.unregister("x")
    refused(E.Error, '"x" does not exist', con.execute, "from x")
    con.unregister("nope")
    refused(E.Error, "which SQL cannot change", con.execute, "insert into d values (1)")
    refused(E.Error, "already exists", con.execute, "create table d (a int)")
    refused(E.Error, "unregister()", con.execute, "drop table d")
    con.execute("create table own (a int)")
    refused(E.Error, "own", con.register, "own", {"a": [1]})
    check(con.execute("show tables").fetchall() == [("own", 0), ("d", 3)], "show tables")
    # Its rows can become a table, a view can read it, and a transaction does not mind.
    with con.transaction():
        con.execute("create table copy as from d; create view v as select a from d where a > 1")
        con.register("more", {"n": [1, 2]})
    check(con.execute("select (select count(*) from copy), a, n from v, more order by n").fetchall() == [(3, 2, 1), (3, 2, 2)], "a copy and a view")
    con.unregister("D")
    refused(E.Error, '"d" does not exist', con.execute, "from v")
    # While somebody reads, a table can go or become another one.
    con.register("big", {"n": list(range(200000))})
    cur = con.execute("select n from big order by n")
    first = cur.fetchmany(10)
    con.register("big", {"n": [7]}); con.unregister("big"); gc.collect()
    check(first + cur.fetchall() == [(i,) for i in range(200000)], "a table that went while it was read")
    # Variables, from the nearest place that has them
    one = {"n": [1]}
    layouts()
    refused(E.Error, '"one" does not exist', con.execute, "from one")  # A dict is too common a thing.
    if pandas:
        global everywhere
        everywhere, near = pandas.DataFrame({"n": [1, 2]}), pandas.DataFrame({"n": [3]})
        check(con.execute("select sum(n) from everywhere").fetchone() == (3,), "a global variable")
        check(con.execute("with q as (from near) select n + ? from q join near using (n)", [1]).fetchone() == (4,), "a variable")
        def inside():
            everywhere = pandas.DataFrame({"n": [5]})
            return bloodyduck.connect().execute("from everywhere").fetchone()
        check(inside() == (5,), "a local variable")
        check(bloodyduck.connect().execute("from near").df().n.tolist() == [3], "a variable, and df()")
        near = pandas.DataFrame({"n": [30]})
        check(con.execute("select n from near").fetchone() == (30,), "a variable with another value")
        con.execute("create table near (n int)")
        check(con.execute("from near").fetchall() == [], "tables come first")
        con.execute("drop table near"); con.execute("insert into own from near")
        check(con.execute("from own").fetchall() == [(30,)], "INSERT from a variable")
        cur = con.executemany("insert into own select n + ? from near", [[1], [2]])
        check(con.execute("from own order by a").fetchall() == [(30,), (31,), (32,)], "executemany with a variable")
        refused(E.Error, "nowhere", con.execute, "from nowhere")
        refused(E.Error, "does not exist", con.execute, "from pandas")
        frames()
    if numpy:
        x = numpy.arange(20, dtype="i4").reshape(4, 5)
        con.register("n", {"a": x[:, 1], "b": numpy.array([1.5, math.nan, 2, 3], ">f8"), "c": numpy.array(["2026-01-01", "NaT", "1900-01-01", "2026-01-02"], "M8[D]"), "d": numpy.array([True, False] * 2), "e": numpy.array(["x", "y"] * 2), "f": [1, 2, 3, 4]})
        got = con.execute("from n").fetchall()
        check(got == [(1, 1.5, T(2026, 1, 1), True, "x", 1), (6, None, None, False, "y", 2), (11, 2.0, T(1900, 1, 1), True, "x", 3), (16, 3.0, T(2026, 1, 2), False, "y", 4)], f"numpy: {got}")
        refused(E.DataError, "one dimension", con.register, "x", {"a": x})
        # Nothing is copied, which only matters to who changes it.
        a = numpy.zeros(100000, "i8"); con.register("n", {"a": a}); a[5] = 9
        check(con.execute("select sum(a) from n").fetchone() == (9,), "numpy is not copied")
    if pyarrow: arrows()
    # Nothing stays behind.
    cur.close(); con.close(); gc.collect()
    check(not bloodyduck._tables._alive, f"{len(bloodyduck._tables._alive)} arrays stay behind")
    def busy(k):
        con = bloodyduck.connect()
        for i in range(60):
            con.register("t", {"a": list(range(k * 100)), "b": [str(j % 7) for j in range(k * 100)]})
            if con.execute("select count(*), sum(a), count(distinct b) from t").fetchone() != (k * 100, k * 50 * (k * 100 - 1), 7): return False
        con.close(); return True
    with ThreadPoolExecutor(6) as pool: check(all(pool.map(busy, range(1, 13))), "threads")
    gc.collect(); check(not bloodyduck._tables._alive, "arrays stay behind after the threads")

def layouts():
    """What Arrow has several layouts for, as no other package is needed to write them."""
    from array import array
    Part, con = bloodyduck._tables.Part, bloodyduck.connect()
    def ints(*xs, code="q"): return array(code, xs)
    views = b"".join([(2).to_bytes(4, "little") + b"\0\xff" + bytes(10), (14).to_bytes(4, "little") + b"long" + bytes(4) + (1).to_bytes(4, "little"), bytes(16)])
    words = Part("z", 3, [None, ints(0, 1, 1, 3, code="i"), b"a\xffb"])
    pairs = lambda keys, values: Part("+s", 3, [None], 0, [("k", keys), ("v", values)])
    def rows(*parts):
        n = parts[0].length
        x = Table([(f"c{i}", p) for i, p in enumerate(parts)], n)
        con.register("x", x)
        cur = con.execute("from x"); return cur.types, cur.fetchall()
    class Table:
        def __init__(self, parts, n): self.parts, self.n = parts, n
        def __arrow_c_stream__(self, _=None):
            # What the stream calls lives as long as the stream itself.
            self.stream = bloodyduck._tables._of_parts(self.parts, self.n)
            return bloodyduck._library.capsule(self.stream)
    def same(part, kind, want):
        got = rows(part)
        check(got == ([kind], [(v,) for v in want]), f"{part.format}: {got} instead of {kind} {want}")
    some = b"\x05"  # The second of three is null.
    same(words, "BLOB", [b"a", b"", b"\xffb"])
    same(Part("Z", 3, [some, ints(0, 2, 2, 3), b"\0\1\2"], 1), "BLOB", [b"\0\1", None, b"\2"])
    same(Part("vz", 3, [None, views, b"-long text here"]), "BLOB", [b"\0\xff", b"long text here", b""])
    same(Part("w:2", 3, [some, b"abcd\xff\0"], 1), "BLOB", [b"ab", None, b"\xff\0"])
    same(Part("c", 3, [some, bytes([2, 9, 0])], 1, words=words), "BLOB", [b"\xffb", None, b"a"])
    same(Part("tts", 3, [some, ints(1, 99999, 86399, code="i")], 1), "TIME", [Clock(0, 0, 1), None, Clock(23, 59, 59)])
    same(Part("ttm", 3, [None, ints(1, 0, 86399999, code="i")]), "TIME", [Clock(0, 0, 0, 1000), Clock(), Clock(23, 59, 59, 999000)])
    same(Part("ttu", 3, [None, ints(1, 0, 3600000000)]), "TIME", [Clock(0, 0, 0, 1), Clock(), Clock(1)])
    same(Part("ttn", 3, [some, ints(1000, 1, 3600000000000)], 1), "TIME", [Clock(0, 0, 0, 1), None, Clock(1)])
    con.execute("set timezone = 'UTC'")
    for unit, k in (("s", 1), ("m", 1000), ("u", 1000000), ("n", 1000000000)):
        same(Part(f"ts{unit}:Europe/Paris", 3, [some, ints(k, 7, -k * 86400)], 1), "TIMESTAMP WITH TIME ZONE", [T(1970, 1, 1, 0, 0, 1, tzinfo=UTC), None, T(1969, 12, 31, tzinfo=UTC)])
        same(Part(f"tD{unit}", 3, [some, ints(k, 7, -k * 90000)], 1), "INTERVAL", [Span(seconds=1), None, Span(hours=-25)])
    same(Part("tiM", 3, [some, ints(1, 5, -14, code="i")], 1), "INTERVAL", [Span(30), None, Span(-14 * 30)])
    same(Part("tiD", 3, [None, ints(1, 2, 0, 0, -3, -4, code="i")]), "INTERVAL", [Span(1, 0, 2000), Span(), Span(-3, 0, -4000)])
    months = b"".join([m.to_bytes(4, "little", signed=True) + d.to_bytes(4, "little", signed=True) + n.to_bytes(8, "little", signed=True) for m, d, n in ((1, -2, 3000), (0, 0, 7), (-1, 0, -1000))])
    same(Part("tin", 3, [some, months], 1), "INTERVAL", [Span(28, 0, 3), None, Span(-30, 0, -1)])
    check(con.execute("select list(c0::varchar) from x").fetchone() == (["1 month -2 days 00:00:00.000003", None, "-1 month -00:00:00.000001"],), "months stay months")
    same(Part("s", 3, [None, ints(1, 0, 1, code="h")], words=Part("tDs", 2, [None, ints(5, 60)])), "INTERVAL", [Span(0, 60), Span(0, 5), Span(0, 60)])
    same(Part("+m", 2, [None, ints(0, 2, 3, code="i")], 0, [("e", pairs(Part("l", 3, [None, ints(1, 2, 1)]), Part("tDs", 3, [some, ints(1, 2, 3)], 1)))]), "MAP(BIGINT, INTERVAL)", [{1: Span(0, 1), 2: None}, {1: Span(0, 3)}])
    def no(kind, words, part):
        try: got = rows(part)
        except bloodyduck.Error as e: check(type(e) is kind and words in str(e) and "c0" in str(e), f"{part.format}: {type(e).__name__} {e}")
        else: check(False, f"{part.format} gives {got}")
    E = bloodyduck
    for f, words_ in (("ttn", "times finer"), ("tDn", "intervals finer"), ("tsn:UTC", "timestamps finer")): no(E.NotSupportedError, words_, Part(f, 1, [None, ints(1)]))
    no(E.DataError, "24:00", Part("ttu", 1, [None, ints(86400000001)]))
    no(E.DataError, "64 bits", Part("tsm:UTC", 1, [None, ints(1 << 62)]))
    no(E.DataError, "that long", Part("tDs", 1, [None, ints(1 << 62)]))
    no(E.DataError, "must be unique", Part("+m", 1, [None, ints(0, 3, code="i")], 0, [("e", pairs(Part("l", 3, [None, ints(1, 2, 1)]), Part("n", 3, [], 3)))]))
    no(E.DataError, "NULL", Part("+m", 1, [None, ints(0, 3, code="i")], 0, [("e", pairs(Part("l", 3, [some, ints(1, 2, 3)], 1), Part("n", 3, [], 3)))]))
    no(E.DataError, "keys and values", Part("+m", 1, [None, ints(0, 3, code="i")], 0, [("e", Part("l", 3, [None, ints(1, 2, 3)]))]))
    # Whatever it is made of, a UUID is text.
    uuid = Part("w:16", 2, [None, bytes(range(16)) + b"\xff" * 16])
    same(uuid, "BLOB", [bytes(range(16)), b"\xff" * 16])
    con.close()

def frames():
    E, con, pd = bloodyduck, bloodyduck.connect(), pandas
    np = numpy
    n = 5000
    r = np.random.default_rng(1)
    gaps = lambda x: pd.Series(x).mask(r.random(n) < 0.1)
    df = pd.DataFrame({
        "i8": r.integers(-128, 128, n, "i1"), "u4": r.integers(0, 2**32, n, "u4"), "i": r.integers(-2**63, 2**63 - 1, n), "f4": r.random(n, "f4"), "f": gaps(r.normal(size=n)),
        "b": r.random(n) < 0.5, "bo": gaps(r.random(n) < 0.5).astype("boolean"), "Int": gaps(r.integers(0, 99, n)).astype("Int64"), "Fl": gaps(r.random(n)).astype("Float32"),
        "s": gaps(r.choice(["x", "", "é🦆", "a longer text than fits into a view"], n)), "o": gaps(r.choice(["x", "y"], n)).astype(object), "cat": gaps(r.choice(["p", "q", "r"], n)).astype("category"),
        "cn": pd.Categorical(r.integers(0, 5, n)), "t": gaps(np.datetime64("2026-01-01T00:00:00") + r.integers(-10**9, 10**9, n).astype("m8[s]")),
        "us": np.datetime64("1960-01-01T00:00:00.000001") + r.integers(0, 10**15, n).astype("m8[us]"), "ns": pd.Series(np.datetime64("2026-01-01", "ns") + r.integers(0, 10**9, n) * np.timedelta64(1000, "ns")),
        "tz": gaps(pd.Series(np.datetime64("2026-06-01T12:00:00") + r.integers(0, 10**6, n).astype("m8[s]")).dt.tz_localize("Asia/Kolkata")),
        "l": pd.Series([None if i % 7 == 0 else list(range(i % 4)) for i in range(n)]), "d": pd.Series([D(2026, 1, 1 + i % 28) for i in range(n)]), "none": [None] * n, "one": 1,
        "lasts": gaps(pd.Series(r.integers(-10**14, 10**14, n) * np.timedelta64(1000, "ns"))), "sec": pd.Series(r.integers(-10**9, 10**9, n).astype("m8[s]")), "raw": pd.Series([None if i % 5 == 0 else bytes([i % 256, 0]) for i in range(n)]),
        "clock": pd.Series([None if i % 6 == 0 else Clock(i % 24, i % 60, 5, i) for i in range(n)])}, index=r.permutation(n))
    def want(v, kind):
        if v is None or v is pd.NaT or v is pd.NA or (isinstance(v, float) and v != v): return None
        if isinstance(v, pd.Timestamp): return v.to_pydatetime()
        if isinstance(v, pd.Timedelta): return v.to_pytimedelta()
        return v.item() if isinstance(v, np.generic) else v
    for name, x in (("whole", df), ("every third", df[::3]), ("backwards", df[::-1]), ("sorted", df.sort_values("i")), ("part", df[1001:4000]), ("no rows", df[:0]), ("one row", df[7:8])):
        con.register("x", x)
        got = con.execute("from x").fetchall()
        for i, c in enumerate(x.columns):
            w = [want(v, c) for v in x[c].tolist()]
            check([g[i] for g in got] == w, f"pandas, {name}, column {c}: {[g[i] for g in got][:5]} instead of {w[:5]}")
    con.register("x", df)
    types = dict(zip(df.columns, con.execute("from x").types))
    check(types == dict(i8="BIGINT", u4="BIGINT", i="BIGINT", f4="DOUBLE", f="DOUBLE", b="BOOLEAN", bo="BOOLEAN", Int="BIGINT", Fl="DOUBLE", s="VARCHAR", o="VARCHAR", cat="VARCHAR", cn="BIGINT", t="TIMESTAMP", us="TIMESTAMP", ns="TIMESTAMP", tz="TIMESTAMP WITH TIME ZONE", lasts="INTERVAL", sec="INTERVAL", raw="BLOB", clock="TIME", l="BIGINT[]", d="DATE", none="BIGINT", one="BIGINT"), f"pandas: {types}")
    a = con.execute("select cat, count(*), sum(i8), sum(f) from x where t > timestamp '2026-01-01' or bo group by cat order by cat nulls last").fetchall()
    b = df[(df.t > pd.Timestamp("2026-01-01")) | df.bo.fillna(False)].groupby("cat", observed=True, dropna=False).agg({"one": "sum", "i8": lambda x: int(x.astype(int).sum()), "f": "sum"})
    check([x[:3] for x in a] == [(None if k != k else k, *v[:2]) for k, v in zip(b.index, b.itertuples(index=False, name=None))] and all(math.isclose(x[3], y) for x, y in zip(a, b.f)), f"a group by of pandas: {a} {b}")
    # Names
    con.register("x", pd.DataFrame([[1, 2, 3, 4]], columns=["a", "a", "A", 7]))
    check(con.execute("from x").columns == ["a", "a_1", "A_2", "7"], f"names that are there twice: {con.execute('from x').columns}")
    con.register("x", pd.DataFrame([[1, 2]], columns=pd.MultiIndex.from_tuples([("a", "b"), ("a", "c")])))
    check(con.execute("from x").columns == ["('a', 'b')", "('a', 'c')"], "names with levels")
    refused(E.DataError, "at least one column", con.register, "x", pd.DataFrame())
    refused(E.DataError, 'column "a"', con.register, "x", pd.DataFrame({"a": [1, "x"]}))
    refused(E.Error, 'column "a"', con.register, "x", pd.DataFrame({"a": [1j]}))
    def read(x): con.register("x", x); return con.execute("from x").fetchall()
    refused(E.DataError, "more than the 64 bits", read, pd.DataFrame({"a": np.array([2**64 - 1], "u8")}))
    refused(E.NotSupportedError, "timestamps finer than a microsecond", read, pd.DataFrame({"a": np.array(["2026-01-01T00:00:00.000000001"], "M8[ns]")}))
    refused(E.NotSupportedError, "intervals finer than a microsecond", read, pd.DataFrame({"a": np.array([1], "m8[ns]")}))
    con.close()

def arrows():
    E, con, pa = bloodyduck, bloodyduck.connect(), pyarrow
    r = random.Random(1)
    # Values of all types, there and back, in all layouts.
    for k in range(150):
        s = shape(r)
        vs = [value(r, s) if r.random() > 0.1 else None for _ in range(r.randrange(1, 30))]
        if not fits(vs): continue
        t = con.execute("select unnest(?) as v", [vs]).arrow() if vs else None
        con.register("x", shuffled(t, r))
        got = [v for v, in con.execute("from x").fetchall()]
        check(alike(got, [from_arrow(v, t.column(0).type) for v in t.column(0).to_pylist()]), f"there and back: {got} instead of {vs}")
    big = pa.table({"m": pa.array([[("k", 1), ("l", None)], None, []], pa.map_(pa.string(), pa.int64())), "f": pa.array([[1, 2], None, [3, None]], pa.list_(pa.int32(), 2)), "h": pa.array([0.5, None, -math.inf], pa.float16()),
                    "n": pa.nulls(3), "nan": pa.array([math.nan, 1, None]), "d": pa.array(["b", "a", None]).dictionary_encode(), "di": pa.array([5, None, 5]).dictionary_encode(), "w": pa.array([Dec("1.25"), None, Dec("-0.01")], pa.decimal128(38, 2)),
                    "x": pa.array([Dec("123456789012345678901234567890.25"), None, Dec("-99999999999999999999999999999999999.99")], pa.decimal256(38, 2))})
    con.register("x", pa.concat_tables([big, big])[1:5])
    got = con.execute("from x").fetchall()
    check(str(got[2]) == str(({"k": 1, "l": None}, [1, 2], 0.5, None, math.nan, "b", 5, Dec("1.25"), Dec("123456789012345678901234567890.25"))) and got[0] == (None, None, None, None, 1.0, "a", None, None, None) and got[3] == got[0], f"rare types: {got}")
    # Everything that hands out Arrow data
    t = pa.table({"a": list(range(100000)), "s": [str(i % 10) for i in range(100000)]})
    for x in (t, t.to_batches(1000)[3], pa.RecordBatchReader.from_batches(t.schema, t.to_batches(777)), con.execute("select 5 as a")):
        con.register("x", x)
        n = con.execute("select count(*) from x").fetchone()[0]
        check(n == {pa.Table: 100000, pa.RecordBatch: 1000, bloodyduck.Cursor: 1}.get(type(x), 100000), f"{type(x)} has {n} rows")
        check(con.execute("select count(*) from x").fetchone()[0] == n, "a stream that was registered can be read twice")
    cur = con.execute("select a, a + 1 as b from x")
    check(con.execute("select b from cur").fetchall() == [(6,)], "the result of one query in another")
    gone = pa.RecordBatchReader.from_batches(t.schema, t.to_batches())
    check(con.execute("select count(*) from gone").fetchone() == (100000,) and con.execute("select count(*) from gone").fetchone() == (0,), "a stream can only be read once")
    if polars:
        x = polars.DataFrame({"a": [1, None, 3], "s": ["x", "a text of more than 12 bytes", None], "c": polars.Series(["k", None, "k"], dtype=polars.Categorical), "e": polars.Series(["k", None, "k"], dtype=polars.Enum(["j", "k"])), "l": [[1], None, []],
                              "t": [T(2026, 1, 1), None, T(1960, 1, 1)], "d": [D(2026, 1, 1), None, D(1960, 1, 1)], "n": [Dec("1.5"), None, Dec("2")], "st": [{"x": 1}, {"x": None}, {"x": 3}], "b": [True, None, False]})
        con.unregister("x")
        got = con.execute("from x").fetchall()
        check(got == [(1, "x", "k", "k", [1], T(2026, 1, 1), D(2026, 1, 1), Dec("1.5"), {"x": 1}, True), (None, "a text of more than 12 bytes") + (None,) * 6 + ({"x": None}, None), (3, None, "k", "k", [], T(1960, 1, 1), D(1960, 1, 1), Dec("2"), {"x": 3}, False)], f"polars: {got}")
        back = con.execute("select a, s, l from x").pl()
        check(back.rows() == [(1, "x", [1]), (None, "a text of more than 12 bytes", None), (3, None, [])], f"pl(): {back}")
        big = polars.concat([x] * 50000, rechunk=False)[1:]
        check(con.execute("select count(*), sum(a), count(distinct s) from big").fetchone() == (149999, 199999, 2), "polars in many pieces")
    def broken():
        yield t.to_batches(1000)[0]
        raise ValueError("the source is broken")
    refused(E.Error, "the source is broken", con.register, "x", pa.RecordBatchReader.from_batches(t.schema, broken()))
    check(con.execute("select count(*) from x").fetchone() == (3,), "what fails takes nothing away")
    # Arrow memory goes back when nobody needs it any more.
    gc.collect(); before = pa.total_allocated_bytes()
    def again(t):
        for i in range(20):
            x = pa.table({"a": pa.array(range(100000 + i))})
            con.register("x", x); con.execute("select sum(a) from x").fetchall(); con.execute("select sum(a) from t").fetchall()
    again(t)
    con.unregister("x"); con.close(); gc.collect()
    check(pa.total_allocated_bytes() - before < 100000, f"{pa.total_allocated_bytes() - before} bytes of Arrow stay behind")

def outside():
    if not pyarrow: return
    with ThreadPoolExecutor(4) as pool: got = list(pool.map(query_outside, all_queries()))
    for problem, _ in got: check(problem is None, problem)
    print(f"Outside: {sum(n for _, n in got)} queries give the same over Arrow tables")

def guard(minutes, gigabytes):
    """Ends the test when it takes too long or too much memory, before it gets in anyone's way."""
    import faulthandler, resource
    faulthandler.dump_traceback_later(minutes * 60, exit=True)
    def look():
        while True:
            time.sleep(0.2)
            if resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1024 if sys.platform == "linux" else 1) > gigabytes << 30:
                print("stopped: the test took too much memory", flush=True); os._exit(3)
    threading.Thread(target=look, daemon=True).start()

if __name__ == "__main__":
    guard(5, 5)
    parts = [x for x in sys.argv[1:] if x.isalpha()] or ["c", "package", "values", "tables", "outside", "sql"]
    def run_tables():
        tables()
        if pyarrow and not subprocess.run([sys.executable, __file__, "tables"], env={**os.environ, "WITHOUT": "pyarrow"}).returncode == 0: check(False, "tables without pyarrow")
    for part in parts:
        begun = time.time()
        {"c": c, "package": package, "values": lambda: values(*([int(x) for x in sys.argv[1:] if x.isdigit()] or [3000, 1])), "tables": run_tables, "outside": outside, "sql": sql}[part]()
        print(f"{part}: {time.time() - begun:.1f} s", flush=True)
    print(f"{done - bad} of {done} checks passed{'' if pyarrow and pandas else ', without ' + ' and '.join(n for n, x in (('pyarrow', pyarrow), ('pandas', pandas)) if not x)}")
    sys.exit(bad > 0)
