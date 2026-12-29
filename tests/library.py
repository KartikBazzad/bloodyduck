#!/usr/bin/env python3
"""Tests BloodyDuck as a library: tests/library.c, and the Python package. Needs tools/build-lib.sh first.

library.py              all of these
library.py c            the C program
library.py package      what the package promises, Ctrl-C, forks and threads
library.py values N S   N random Python values as parameters, from seed S, which have to come back as they were
library.py sql          every query of tests/sql, against what the program prints. With pyarrow and pandas, also through them
"""
import datetime, decimal, gc, json, math, os, pathlib, random, re, signal, subprocess, sys, tempfile, threading, time
from concurrent.futures import ThreadPoolExecutor
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "python"))
import bloodyduck

try: import pyarrow
except ImportError: pyarrow = None
try: import pandas
except ImportError: pandas = None
D, T, Dec = datetime.date, datetime.datetime, decimal.Decimal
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
            refused(E.OperationalError, "", E.connect, path)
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
    refused(E.DataError, "too large", con.execute, "select ?", [1 << 63])
    refused(E.DataError, "bytes", con.execute, "select ?", [b"x"])
    refused(E.DataError, "18", con.execute, "select ?", [Dec("1234567890.1234567890")])
    refused(E.DataError, "both", con.execute, "select ?", [[1, "a"]])
    refused(E.DataError, "", con.execute, "select cast(? as int)", ["x"])
    refused(E.InterfaceError, "nothing was run", con.cursor().fetchall)
    refused(OverflowError, "9999", lambda: con.execute("select date '20000-01-01'").fetchall())
    check(con.execute("select $1, $1, ?", [3]).fetchone() == (3, 3, 3), "a value used twice")
    check(con.execute("select count(*) from range(?) limit ?", [10, 1]).fetchone() == (10,), "parameters of functions")
    check(con.execute("select x from (values (1), (2), (3)) t(x) where x in (?, ?) order by 1", [3, 1]).fetchall() == [(1,), (3,)], "IN")
    check(con.execute("select list_contains(?, 2)", [[1, 2]]).fetchone() == (True,), "a list")
    utc = datetime.timezone(datetime.timedelta(hours=2))
    check(con.execute("select ?", [T(2026, 1, 1, 12, tzinfo=utc)]).fetchone() == (T(2026, 1, 1, 10),), "a time zone")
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
    k = r.randrange(9 if deep < 3 else 7)
    if k < 7: return ("bool", "int", "real", "text", "date", "time", ("dec", r.randrange(1, 19)))[k]
    if k == 7: return ("list", shape(r, deep + 1))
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
    if s[0] == "dec":
        scale = r.randrange(s[1] + 1)
        return Dec(r.randrange(-10**s[1] + 1, 10**s[1])).scaleb(-scale, decimal.Context(prec=40))
    if s[0] == "list": return [value(r, s[1], deep + 1) for _ in range(r.randrange(4))]
    return {n: value(r, x, deep + 1) for n, x in s[1]}

def alike(a, b, off=0):
    if isinstance(a, float) and isinstance(b, float): return a == b or (math.isnan(a) and math.isnan(b)) or math.isclose(a, b, rel_tol=off)
    if isinstance(a, list): return isinstance(b, list) and len(a) == len(b) and all(alike(x, y, off) for x, y in zip(a, b))
    if isinstance(a, dict): return isinstance(b, dict) and list(a) == list(b) and all(alike(a[k], b[k], off) for k in a)
    return a == b and (type(a) is type(b) or isinstance(a, Dec))

def fits(v):
    """Whether the numbers of a list have room for one type of DECIMAL."""
    if isinstance(v, dict): return all(map(fits, v.values()))
    if not isinstance(v, list): return True
    try: t = bloodyduck._values._written(v)[0]
    except bloodyduck._values.Unfit: return False
    def wide(t): return isinstance(t, tuple) and (t[1] > 18 if t[0] == "dec" else wide(t[1]) if t[0] == "list" else any(wide(x) for _, x in t[1]))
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
    if isinstance(v, T):
        s = v.isoformat(" ").rstrip("0") if v.microsecond else v.isoformat(" ")
        return s == j
    if isinstance(v, D): return v.isoformat() == j
    if isinstance(v, Dec): return isinstance(j, (str, int, float)) and Dec(str(j)) == v
    if isinstance(v, str):
        if v == j: return True
        try: return plain(json.loads(v, object_pairs_hook=Pairs)) == j
        except ValueError: return False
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
            return (None if p.returncode and re.sub(r"byte \d+", "", str(e)) == re.sub(r"byte \d+", "", p.stderr.strip().split("\nThe open transaction")[0]) else f"{name}: {e}, and the program: {p.stderr.strip()[:200]}"), 0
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
            t.validate(full=True)
            if t.num_rows != len(rows): return f"{name}: arrow has {t.num_rows} rows", 0
            for i in range(t.num_columns):
                got = t.column(i).to_pylist()
                # The query ran again, and the last digit of a sum of DOUBLE depends on which core was done first.
                if not re.search(r"random", q) and not all(alike(x[i], y, 1e-12) or x[i] == y for x, y in zip(rows, got)): return f"{name}: arrow has another column {i}", 0
        if pandas:
            df = again().df()
            if df.shape != (len(rows), len(columns)): return f"{name}: df has the shape {df.shape}", 0
        return None, 0
    except Exception as e: return f"{name}: {type(e).__name__} {e}", 0
    finally: con.close()

class Pairs:
    def __init__(self, pairs): self.pairs = pairs

def plain(v):
    if isinstance(v, Pairs): return dict((f"{k}\0{i}", plain(x)) for i, (k, x) in enumerate(v.pairs))
    return [plain(x) for x in v] if isinstance(v, list) else v

def sql():
    jobs = []
    for f in sorted((ROOT / "tests/sql").glob("*.sql")):
        setup, *queries = f.read_text().split("-- check\n")
        for i, q in enumerate(x for part in queries for x in re.split(r";[^;\n]*(?:\n|$)", part.strip() + "\n") if x.strip()):
            jobs.append((f"{f.stem}#{i + 1}", setup, q))
    with ThreadPoolExecutor(4) as pool: got = list(pool.map(query, jobs))
    for problem, _ in got: check(problem is None, problem)
    print(f"SQL: {sum(p is None for p, _ in got)} of {len(got)} queries give what the program prints, {sum(s for _, s in got)} of them have no fixed answer")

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
    guard(3, 5)
    what = sys.argv[1] if len(sys.argv) > 1 else ""
    if what in ("", "c"): c()
    if what in ("", "package"): package()
    if what in ("", "values"): values(*(int(x) for x in (sys.argv[2:] or [3000, 1])))
    if what in ("", "sql"): sql()
    print(f"{done - bad} of {done} checks passed{'' if pyarrow and pandas else ', without ' + ' and '.join(n for n, x in (('pyarrow', pyarrow), ('pandas', pandas)) if not x)}")
    sys.exit(bad > 0)
