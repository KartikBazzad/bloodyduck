#!/usr/bin/env python3
"""Several database files at once: ATTACH, DETACH, USE and schemas.

attach.py                       step by step, then a file that DuckDB and BloodyDuck fill with the same script
attach.py random [N] [SEED]     N random scripts of 45 statements over three files, in BloodyDuck and DuckDB
attach.py crowd [SECONDS]       many programs with the same two files attached, some of them killed at random
"""
import os, pathlib, random, signal, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
ROOT = pathlib.Path(__file__).resolve().parent.parent
DUCK = os.environ.get("BLOODYDUCK") or str(ROOT / "bin/bloodyduck")
sys.path[:0] = [str(ROOT / "python"), str(ROOT / "tests")]

def shell(*args, sql=(), ok=True, stdin=None):
    p = subprocess.run([DUCK, *args, "-csv", *(x for q in sql for x in ("-c", q))], capture_output=True, text=True, timeout=100, input=stdin)
    assert (p.returncode == 0) == ok, f"{sql}: {p.stdout} {p.stderr}"
    return [l for l in p.stdout.splitlines()] if ok else p.stderr

# ---------------------------------------------------------------- random scripts

DBS, SCHEMAS, TABLES = ("one", "two", "three"), ("", "raw."), "tu"
ALL = [f"{d}.{s or 'main.'}{t}" for d in DBS for s in SCHEMAS for t in TABLES]
FEW = "select range as k, 'first ' || range as v from range(40)"
LOOK = "select count(*), sum(k), min(v), max(v) from {}"
LISTS = ["select database_name, schema_name, table_name from duckdb_tables() where not temporary", "select database_name, schema_name from duckdb_schemas() where not internal and database_name <> 'temp'",
         "select database_name, readonly from duckdb_databases() where not internal", "select database_name, schema_name, view_name from duckdb_views() where not internal"]

def statement(r, d, inside):
    any_ = lambda: r.choice(["", "", "raw.", *(f"{b}.{s}" for b in DBS for s in SCHEMAS)]) + r.choice(TABLES)
    t, u, b = any_(), any_(), r.choice(DBS)
    rows = lambda: f"select range + {r.randrange(99)} as k, 'v' || (range % {r.randint(1, 20)}) as v from range({r.choice([1, 5, 300, 130000])})"
    kinds = [
        (16, lambda: f"create table {t} as {rows()}"), (5, lambda: f"create or replace table {t} as from {u} where k < 50"), (4, lambda: f"create table {'' if inside else 'if not exists '}{t} (k bigint, v varchar)"),
        (9, lambda: f"insert into {t} {rows()}"), (9, lambda: f"insert into {t} select * from {u} where k < 200"), (5, lambda: f"update {t} set k = k + 1 where k % 3 = 0"),
        (4, lambda: f"delete from {t} where k in (select k from {u} where k % 2 = 0)"), (4, lambda: f"drop table {t}"), (3, lambda: f"drop table if exists {t}"),
        (12, lambda: LOOK.format(t)), (5, lambda: f"select count(*) from {t} as x join {u} as y on x.k = y.k where x.k < 40 and y.k < 40"),
        (7, lambda: f"create schema {r.choice(['', '' if inside else 'if not exists '])}{r.choice(['', b + '.'])}raw"), (2, lambda: f"drop schema {r.choice(['', b + '.'])}raw{r.choice(['', ' cascade'])}"),
        (7, lambda: f"use {r.choice([b, b, b + '.raw', 'raw', 'main'])}"), (3, lambda: "select current_database(), current_schema()"), (8, lambda: r.choice(LISTS)),
        (2, lambda: f"create or replace view {r.choice(['', 'raw.'])}w as select k + 1 as k, v from {r.choice(ALL)}"), (3, lambda: LOOK.format(r.choice(["", "raw.", b + "."]) + "w")),
        (2, lambda: f"alter table {t} rename to {r.choice(TABLES)}"), (2, lambda: f"alter table {t} add column if not exists x bigint default 4"), (2, lambda: f"select count(columns(*)) from {t}"),
        (2, lambda: f"create or replace temp table q as from {t} where k < 9"), (2, lambda: LOOK.format("q")), (1, lambda: f"insert into {t} select k, v from q"),
    ]
    if inside: kinds += [(30, lambda: r.choice(["commit", "commit", "commit", "rollback"]))]
    else: kinds += [(9, lambda: "begin"), (5, lambda: f"detach {r.choice(['', 'database ', 'database if exists '])}{r.choice(DBS[1:])}"), (2, lambda: f"checkpoint {b}"),
                    (11, lambda: (lambda x: f"attach {r.choice(['', 'if not exists '])}'{d}/{x}.db'{r.choice(['', ' as ' + x])}{r.choice([''] * 9 + [' (read_only)'])}")(r.choice(DBS[1:])))]
    return r.choices([k[1] for k in kinds], [k[0] for k in kinds])[0]()

def script(seed):
    from transactions import Ours, theirs, FAILED
    r = random.Random(seed)
    with tempfile.TemporaryDirectory() as tmp:
        a, b = f"{tmp}/a", f"{tmp}/b"
        os.mkdir(a); os.mkdir(b)
        s, got, inside, broken = Ours(f"{a}/one.db"), [], False, False
        qs = [f"attach '{a}/two.db'", f"attach '{a}/three.db'", "create schema raw", "create schema two.raw", "create schema three.raw", *(f"create table {t} as {FEW}" for t in r.sample(ALL, 7))][:r.choice([0, 2, 5, 12, 12, 12])]
        got += [s.run(q) for q in qs]
        for _ in range(45):
            q = r.choice(["commit", "rollback"]) if broken and r.random() < .7 else statement(r, a, inside)
            qs.append(q); got.append(s.run(q))
            failed = got[-1] == FAILED
            if failed and q.startswith("checkpoint") and "read-only" in s.said: got[-1] = []  # DuckDB does nothing.
            if q == "begin": inside = True
            elif q in ("commit", "rollback"): inside = broken = False
            elif failed and inside: broken = True
        if inside: qs.append("rollback"); got.append(s.run("rollback"))
        s.leave()
        # Everything that is there, with the files one way round and the other.
        afters = [[f"attach '{a}/{x}.db'" for x in DBS if x != first] + [LOOK.format(t) for t in ALL] + LISTS[:2] for first in DBS]
        for first, after in zip(DBS, afters):
            s = Ours(f"{a}/{first}.db"); got += [s.run(q) for q in after]; s.leave()
        other = lambda l: [q.replace(a, b) for q in l]
        want = theirs(f"{b}/one.db", other(qs))
        for first, after in zip(DBS, afters): want += theirs(f"{b}/{first}.db", other(after))
    every = qs + [q for l in afters for q in l]
    for i, (x, y) in enumerate(zip(got, want)):
        if x != y:
            print(f"FAIL {seed}: {'after reopening: ' if i >= len(qs) else ''}{every[i]}\n     ours {x}, DuckDB {y}\n     after: " + "; ".join(every[:min(i, len(qs))][-16:]), flush=True)
            return False, 0, 0
    return True, got.count(FAILED), len(got)

def scripts(n, seed):
    with ThreadPoolExecutor(4) as pool: done = list(pool.map(script, range(seed * 10000, seed * 10000 + n)))
    print(f"{sum(d[0] for d in done)} of {n} scripts over three files match DuckDB, with {sum(d[2] for d in done)} statements, of which {sum(d[1] for d in done)} were refused")
    sys.exit(not all(d[0] for d in done))

# ---------------------------------------------------------------- step by step

def magic(path): return [open(path, "rb").read()[i:i + 8][::-1] for i in (0, 4096)]

def steps(tmp):
    import bloodyduck
    one, two = f"{tmp}/one.bdb", f"{tmp}/last_year.bdb"
    rows = lambda c, q: c.execute(q).fetchall()
    def fails(c, q, why, kind=bloodyduck.Error):
        try: c.execute(q)
        except kind as e: assert why in str(e), str(e)
        else: raise AssertionError(f"{q} worked")
    a = bloodyduck.connect(one)
    a.execute("create table birds as select range id from range(10)")
    a.execute(f"attach '{two}'")
    a.execute("create table last_year.birds as select range id from range(3)")
    assert rows(a, "select (select count(*) from birds), (select count(*) from last_year.birds)") == [(10, 3)]
    assert rows(a, "select database_name, path from duckdb_databases() where not internal order by all") == [("last_year", os.path.realpath(two)), ("one", os.path.realpath(one))]
    # The format is only new where something is in a schema.
    b = bloodyduck.connect(two)
    before = pathlib.Path(two).read_bytes()[:8]
    a.execute("create schema last_year.raw"); a.execute("create table last_year.raw.t as select 1 x")
    assert rows(b, "from raw.t") == [(1,)] and pathlib.Path(one).read_bytes()[:8] == before, "the other file got the new format"
    # What another program writes to an attached file is there with the next statement, but not in the middle of a transaction.
    b.execute("insert into birds values (100)")
    assert rows(a, "select count(*) from last_year.birds") == [(4,)]
    a.execute("begin"); assert rows(a, "select count(*) from birds") == [(10,)]
    b.execute("insert into birds values (101)")
    assert rows(a, "select count(*) from last_year.birds") == [(4,)], "a transaction reads one version of every file"
    fails(a, "insert into last_year.birds values (1)", "run the transaction again")
    a.execute("rollback")
    assert rows(a, "select count(*) from last_year.birds") == [(5,)]
    # A transaction holds the lock of one file only, and only that of the one it changes.
    b.execute("set lock_timeout = '50ms'")
    c = bloodyduck.connect(one); c.execute("set lock_timeout = '50ms'")
    a.execute("begin"); a.execute("insert into last_year.birds select id + 200 from birds")
    c.execute("insert into birds values (11)")
    fails(b, "insert into birds values (1)", "is being written by another program")
    fails(a, "insert into birds values (1)", "a single transaction can only write to a single attached database")
    b.execute("insert into birds values (102)")
    a.execute("rollback")
    a.execute("begin"); a.execute("insert into last_year.birds select id + 200 from birds"); a.execute("commit")
    assert rows(b, "select count(*) from birds") == [(17,)] and rows(c, "select count(*) from birds") == [(11,)]
    # After ROLLBACK TO a point before the first change, a transaction may change another file.
    a.execute("begin"); a.execute("savepoint s"); a.execute("insert into last_year.birds values (0)"); a.execute("rollback to s")
    a.execute("insert into birds values (12)"); a.execute("commit")
    assert rows(b, "select count(*) from birds") == [(17,)] and rows(c, "select count(*) from birds") == [(12,)]
    b.execute("insert into birds values (103)"); c.execute("insert into birds values (13)")
    # The same file twice, by whatever name, and files that are none.
    os.symlink(two, f"{tmp}/link.bdb"); pathlib.Path(f"{tmp}/text.bdb").write_text("This is not a database at all, only a longer text. " * 200)
    fails(a, f"attach '{two}' as again", "already attached"); fails(a, f"attach '{tmp}/link.bdb'", "already attached by database \"last_year\"")
    fails(a, f"attach '{one}' as again", "already attached"); fails(a, f"attach '{tmp}/text.bdb'", "not a")
    fails(a, f"attach '{tmp}/nothere/x.bdb'", "IO Error"); fails(a, f"attach '{tmp}/new.bdb' (read_only)", "new.bdb")
    assert not os.path.exists(f"{tmp}/new.bdb")
    assert [x[0] for x in rows(a, "select database_name from duckdb_databases() where not internal order by 1")] == ["last_year", "one"]
    # Only reading: many can, and nothing is changed.
    a.execute("detach last_year"); fails(a, "from last_year.birds", "last_year")
    a.execute(f"attach '{two}' as old (read_only)")
    fails(a, "insert into old.birds values (1)", "read-only"); fails(a, "create schema old.x", "read-only"); fails(a, "checkpoint old", "read-only")
    b.execute("insert into birds values (104)"); assert rows(a, "select count(*) from old.birds") == [(19,)]
    a.execute("create table copy as from old.birds"); assert rows(c, "select count(*) from copy") == [(19,)]
    # A file that is replaced, or goes away, while it is attached.
    b.execute("checkpoint"); b.execute("insert into birds values (105)"); assert rows(a, "select count(*) from old.birds") == [(20,)]
    a.execute("detach old"); a.execute(f"attach '{two}' as old")
    a.execute("checkpoint old"); assert rows(b, "select count(*) from birds") == [(20,)]
    os.rename(two, two + ".moved"); assert rows(a, "select count(*) from old.birds") == [(20,)]
    fails(a, "insert into old.birds values (2)", "was moved or removed"); a.execute("insert into birds values (14)")
    os.rename(two + ".moved", two); a.execute("insert into old.birds values (106)"); assert rows(b, "select count(*) from birds") == [(21,)]
    # Closing one of them leaves the other, and lets go of its lock.
    a.execute("use old"); fails(a, "detach old", "detach"); a.execute("insert into birds values (107)"); a.execute("use one"); a.execute("detach old")
    b.execute("insert into birds values (108)"); assert rows(b, "select count(*) from birds") == [(23,)]
    # A rule or a number that fails in one file leaves both as they were.
    a.execute(f"attach '{two}' as old")
    a.execute("create table old.k (id int primary key)"); a.execute("insert into old.k from range(5)")
    fails(a, "insert into old.k select id from birds", "uplicate", bloodyduck.IntegrityError); assert rows(b, "select count(*) from k") == [(5,)]
    assert rows(a, "select sum(mistakes) from check_indexes()") in ([(0,)], [(None,)])
    a.close(); b.close(); c.close()
    # In memory with files, and the other way round.
    m = bloodyduck.connect(); m.execute(f"attach '{two}' as f"); m.execute("create table t as from f.birds"); m.execute("create table f.back as from t"); m.execute("attach ':memory:' as x"); m.execute("create table x.t as from f.back"); assert rows(m, "select count(*) from x.t") == [(23,)]; m.close()
    # Scripts, which save at the end of a file's turn: all files are saved, and a failure keeps what came before.
    swap = [f"attach '{two}' as f"] + [q for i in range(6) for q in (f"create table p{i} as select {i} x", f"create table f.p{i} as select {i * 2} x")]
    shell(one, sql=swap)
    assert shell(one, sql=[f"attach '{two}' as f", "select (select x from p5), (select x from f.p5)"])[1:] == ["5,10"]
    err = shell(one, sql=[f"attach '{two}' as f", "insert into p0 values (7)", "insert into f.p0 values (8)", "insert into nothere values (1)"], ok=False)
    assert "nothere" in err and shell(one, sql=[f"attach '{two}' as f", "select (select count(*) from p0), (select count(*) from f.p0)"])[1:] == ["2,2"], err
    shell(one, stdin=f"attach '{two}' as f; begin; insert into f.p0 values (9); insert into f.p1 values (9);")  # Without COMMIT.
    assert shell(two, sql=["select (select count(*) from p0), (select count(*) from p1)"])[1:] == ["2,1"]
    # An import that does not fit in memory, into the file that is not the main one.
    shell(one, "-memory", "40MB", sql=[f"attach '{two}' as f", "create table f.big as select range x, 'row ' || range y from range(3000000)", "create table big as select * from f.big where x % 2 = 0"])
    assert shell(two, sql=["select count(*), sum(x) from big"])[1:] == ["3000000,4499998500000"] and shell(one, sql=["select count(*) from big"])[1:] == ["1500000"]
    shell(one, sql=["use_nothing"], ok=False)

def same_script(tmp):
    """The same script with schemas and two files, in both programs."""
    sql = "attach '{}/two.db'; create schema raw; create table raw.birds as select range as id, 'bird ' || range as name from range(1000); create table seen as select id, id % 7 as n from raw.birds;" \
          "create schema two.old; create table two.old.birds as select * from raw.birds where id % 2 = 0; create view two.v as select count(*) as n from old.birds; use two.old; create table t as select b.name, s.n from birds as b join one.seen as s using (id);" \
          "use one; update seen set n = (select count(*) from two.old.t where two.old.t.n = seen.n); insert into two.old.birds select id + 5000, name from raw.birds where id < 10; delete from raw.birds where id not in (select id from two.old.birds);"
    for d in ("a", "b"): os.mkdir(f"{tmp}/{d}")
    shell(f"{tmp}/a/one.db", stdin=sql.format(f"{tmp}/a"))
    subprocess.run(["duckdb", "-no-agent", f"{tmp}/b/one.db"], input=sql.format(f"{tmp}/b"), text=True, check=True, capture_output=True)
    for q in ("from one.raw.birds order by all", "from one.seen order by all", "from two.old.birds order by all", "from two.old.t order by all", "from two.v", "select database_name, schema_name, table_name from duckdb_tables() order by all"):
        both = [[f"attach '{tmp}/{d}/two.db'", q] for d in "ab"]
        ours = shell(f"{tmp}/a/one.db", sql=both[0])
        theirs = subprocess.run(["duckdb", "-no-agent", "-csv", f"{tmp}/b/one.db", "-c", both[1][0], "-c", q], text=True, check=True, capture_output=True).stdout.splitlines()
        assert ours == theirs and len(ours) > 1, (q, ours[:5], theirs[:5])

# ---------------------------------------------------------------- many programs

ACCOUNTS, MONEY = 20, 1000

def writer(tmp, who, seed):
    """Moves money between accounts of one file at a time, and notes it there. Every second writer has the files the other way round."""
    import bloodyduck
    r, n = random.Random(seed), {"a": 0, "b": 0}
    main, other = ("a", "b") if seed % 2 else ("b", "a")
    con = bloodyduck.connect(f"{tmp}/{main}.bdb")
    con.execute("set lock_timeout = '60s'"); con.execute(f"attach '{tmp}/{other}.bdb'")
    while True:
        f, g = r.sample("ab", 2)
        x, y, money = *r.sample(range(ACCOUNTS), 2), r.randrange(1, 50)
        try:
            if r.random() < .1 and con.execute("select current_database()").fetchone()[0] == main: con.execute(f"detach {other}"); con.execute(f"attach '{tmp}/{other}.bdb'")
            if r.random() < .2: con.execute(f"use {r.choice('ab')}")
            con.execute("begin")
            if r.random() < .5: con.execute(f"select count(*) from {g}.raw.moves").fetchone()
            con.execute(f"update {f}.accounts set money = money + case id when ? then ? else ? end where id in (?, ?)", [x, -money, money, x, y])
            con.execute(f"insert into {f}.raw.moves values (?, ?, ?)", [who, n[f], money])
            if r.random() < .1: con.execute("rollback"); continue
            con.execute("commit")
            n[f] += 1
            if r.random() < .05: con.execute(f"checkpoint {f}")
        except bloodyduck.Error as e:
            if "run the transaction again" not in str(e): raise
            con.execute("rollback"); continue
        print(n["a"], n["b"], flush=True)

def reader(tmp, who, seed):
    import bloodyduck
    con, looks = bloodyduck.connect(f"{tmp}/a.bdb", read_only=seed % 2 == 0), 0
    con.execute(f"attach '{tmp}/b.bdb'" + (" (read_only)" if seed % 2 == 0 else ""))
    q = " union all ".join(f"select '{f}', (select sum(money) from {f}.accounts), who, count(*), min(n), max(n) from {f}.raw.moves group by who" for f in "ab") + " order by all"
    while True:
        con.execute("begin"); now = con.execute(q).fetchall()
        for f, money, w, count, lo, hi in now: assert (money, lo, hi) == (ACCOUNTS * MONEY, 0, count - 1), (f, money, w, count, lo, hi)
        time.sleep(random.random() / 50)
        assert con.execute(q).fetchall() == now, "a transaction saw two versions"
        con.execute("commit"); looks += 1
        print(looks, 0, flush=True)

def crowd(seconds, seed=1):
    r, env = random.Random(seed), {**os.environ, "PYTHONPATH": str(ROOT / "python")}
    with tempfile.TemporaryDirectory() as tmp:
        for f in "ab": shell(f"{tmp}/{f}.bdb", sql=[f"create table accounts as select range id, {MONEY} money from range({ACCOUNTS})", "create schema raw", "create table raw.moves (who int, n int, money int, primary key (who, n))"])
        logs, all_, killed = {}, {}, 0
        def start(kind):
            nr = len(all_) + 1
            logs[nr] = f"{tmp}/{nr}.log"
            all_[nr] = kind, subprocess.Popen([sys.executable, __file__, kind, tmp, str(nr), str(seed * 1000 + nr)], env=env, stdout=open(logs[nr], "w"), stderr=open(logs[nr] + ".err", "w"))
        for kind in ["writer"] * 5 + ["reader"] * 3: start(kind)
        end = time.time() + seconds
        try:
            while time.time() < end:
                time.sleep(r.random() * .6)
                gone = [k for k, (_, p) in all_.items() if p.poll() is not None and p.returncode != -signal.SIGKILL]
                assert not gone, pathlib.Path(logs[gone[0]] + ".err").read_text()[-2000:]
                k = r.choice([k for k, (_, p) in all_.items() if p.poll() is None])
                all_[k][1].kill(); all_[k][1].wait(); killed += 1
                start(all_[k][0])
        finally:
            for _, p in all_.values(): p.kill(); p.wait()
        told = {k: [int(x) for x in pathlib.Path(logs[k]).read_text().splitlines()[-1].split()] for k in all_ if pathlib.Path(logs[k]).read_text().endswith("\n")}
        total = 0
        for i, f in enumerate("ab"):
            db = f"{tmp}/{f}.bdb"
            assert shell(db, sql=["select sum(money), count(*) from accounts"])[1:] == [f"{ACCOUNTS * MONEY},{ACCOUNTS}"]
            assert shell(db, sql=["select sum(mistakes) from check_indexes()"])[1:] == ["0"]
            there = {int(w): int(n) for w, n in (l.split(",") for l in shell(db, sql=["select who, count(*) from raw.moves group by who"])[1:])}
            total += sum(there.values())
            for k, n in told.items():
                if all_[k][0] == "writer": assert n[i] <= there.get(k, 0) <= n[i] + 1, f"writer {k} was told {n[i]} commits in {f}, and {there.get(k, 0)} are there"
        looks = sum(n[0] for k, n in told.items() if all_[k][0] == "reader")
        assert looks > 20 and total > 50, (looks, total)
        print(f"attach ok: {total} commits in two files, {looks} looks at both, {killed} programs killed")

if __name__ == "__main__":
    what, *rest = sys.argv[1:] or ["steps"]
    if what in ("writer", "reader"): {"writer": writer, "reader": reader}[what](rest[0], int(rest[1]), int(rest[2]))
    elif what == "random": scripts(int((rest or ["100"])[0]), int((rest[1:] or ["1"])[0]))
    elif what == "crowd": crowd(float((rest or ["20"])[0]))
    else:
        for part in (steps, same_script):
            with tempfile.TemporaryDirectory() as tmp: part(tmp)
        print("attach ok: steps, and the same script in both programs")
