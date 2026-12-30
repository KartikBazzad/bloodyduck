#!/usr/bin/env python3
"""Several programs on one database file, all at the same time, some of them killed at random.

several.py [SECONDS] [SEED]

Writers move money between accounts and note each move. What a writer was told is committed must be there in the end,
the money must always add up, and every reader must see one version at a time, never an earlier one than before.
"""
import os, pathlib, random, signal, subprocess, sys, tempfile, time
ROOT = pathlib.Path(__file__).resolve().parent.parent
DUCK = os.environ.get("BLOODYDUCK") or str(ROOT / "bin/bloodyduck")
ACCOUNTS, MONEY = 40, 1000

def shell(db, *sql, ok=True, flags=()):
    p = subprocess.run([DUCK, db, "-csv", *flags, *(x for q in sql for x in ("-c", q))], capture_output=True, text=True, timeout=100)
    assert (p.returncode == 0) == ok, f"{sql}: {p.stdout} {p.stderr}"
    return [l.split(",") for l in p.stdout.splitlines()[1:]] if ok else p.stderr

def expected(e):  # What may go wrong for a writer when there are others.
    return "run the transaction again" in str(e)

def writer(db, who, seed):
    import bloodyduck
    r, con, n, again = random.Random(seed), bloodyduck.connect(db), 0, 0
    con.execute("set lock_timeout = '60s'")
    while True:
        a, b, money = *r.sample(range(ACCOUNTS), 2), r.randrange(1, 50)
        kind = r.random()
        try:
            if kind < .5:  # Reads first, so somebody else may be faster.
                con.execute("begin")
                x, y = (con.execute("select money from accounts where id = ?", [i]).fetchone()[0] for i in (a, b))
                con.execute("update accounts set money = ? where id = ?", [x - money, a])
                con.execute("update accounts set money = ? where id = ?", [y + money, b])
                con.execute("insert into moves values (?, ?, ?, repeat('x', ?))", [who, n, money, r.randrange(0, 4000)])
                con.execute("rollback" if kind < .05 else "commit")
                if kind < .05: continue
            elif kind < .85:  # Starts with a change, so it only waits.
                con.execute("begin")
                con.execute("update accounts set money = money + case id when ? then ? else ? end where id in (?, ?)", [a, -money, money, a, b])
                con.execute("insert into moves values (?, ?, ?, null)", [who, n, money])
                con.execute("commit")
            elif kind < .93:  # Every statement by itself. Rows for many blocks, and gone again.
                con.execute("insert into moves select ?, ?, ?, 'many ' || range from range(1)", [who, n, money])
                con.execute("create table if not exists bulk as select range x, 'row ' || range y from range(200000)")
                con.execute("drop table if exists bulk")
            else:
                con.execute("insert into moves values (?, ?, ?, 'one')", [who, n, money])
                con.execute("checkpoint")
        except bloodyduck.Error as e:
            if not expected(e): raise
            again += 1
            con.execute("rollback")
            continue
        n += 1
        print(n, again, flush=True)

def reader(db, who, seed):
    import bloodyduck
    con, seen, looks = bloodyduck.connect(db, read_only=seed % 2 == 0), {}, 0
    while True:
        con.execute("begin")
        money = con.execute("select sum(money), count(*) from accounts").fetchone()
        assert money == (ACCOUNTS * MONEY, ACCOUNTS), f"the money is {money}"
        q = "select who, count(*), min(n), max(n), count(distinct n) from moves group by who order by who"
        now = con.execute(q).fetchall()
        for w, count, lo, hi, kinds in now:
            assert (lo, hi, kinds) == (0, count - 1, count), f"writer {w} has {count} moves from {lo} to {hi}, {kinds} different ones"
            assert count >= seen.get(w, 0), f"writer {w} had {seen[w]} moves, and now {count}"
            seen[w] = count
        assert len(now) >= len(seen)
        time.sleep(random.random() / 50)
        assert con.execute(q).fetchall() == now, "a transaction saw two versions"
        con.execute("commit")
        looks += 1
        print(looks, 0, flush=True)

def small_checks(db):
    """What one program sees of another, step by step."""
    import bloodyduck
    a, b = bloodyduck.connect(db), bloodyduck.connect(db)
    rows = lambda c, q="from t order by x": [x[0] for x in c.execute(q).fetchall()]
    def fails(c, q, why):
        try: c.execute(q)
        except bloodyduck.Error as e:
            assert why in str(e), str(e)
            # What can be tried again.
            assert isinstance(e, bloodyduck.OperationalError) == ("program" in why or "again" in why or "moved" in why), type(e)
        else: raise AssertionError(f"{q} worked")
    a.execute("create table t (x int)"); a.execute("insert into t values (1)")
    assert rows(b) == [1]
    b.execute("create temp table mine as select 5 x"); b.execute("insert into t values (2)")
    assert rows(a) == [1, 2] and rows(b, "from mine") == [5]
    # Nobody sees what is not committed, and nobody waits to read.
    a.execute("begin"); a.execute("insert into t values (3)")
    assert rows(b) == [1, 2] and rows(a) == [1, 2, 3]
    b.execute("set lock_timeout = '50ms'")
    fails(b, "insert into t values (4)", "is being written by another program")
    b.execute("insert into mine values (6)")
    a.execute("commit")
    assert rows(b) == [1, 2, 3]
    b.execute("insert into t values (4)")
    # A transaction stays with the version it has read, and cannot change it once there is another.
    a.execute("begin"); assert rows(a) == [1, 2, 3, 4]
    b.execute("insert into t values (5)")
    assert rows(a) == [1, 2, 3, 4]
    fails(a, "insert into t values (6)", "run the transaction again")
    b.execute("insert into t values (6)")
    a.execute("rollback"); assert rows(a) == [1, 2, 3, 4, 5, 6]
    # After an error the lock is free, even before ROLLBACK.
    a.execute("begin"); a.execute("delete from t"); fails(a, "select nothing from t", "nothing")
    b.execute("insert into t values (7)")
    a.execute("rollback"); assert rows(a) == [1, 2, 3, 4, 5, 6, 7]
    # A statement that fails half way through leaves nothing, and no lock.
    fails(a, "insert into t select case when range = 150000 then 'x'::varchar else '1' end::int from range(200000)", "x")
    assert rows(b, "select count(*) from t") == [7]
    b.execute("insert into t values (8)")
    # The file is replaced under both, in a transaction too.
    a.execute("begin"); assert len(rows(a)) == 8
    b.execute("checkpoint"); b.execute("insert into t values (9)")
    assert len(rows(a)) == 8
    a.execute("commit"); assert len(rows(a)) == 9
    a.execute("alter table t add column y varchar default 'new'"); assert b.execute("select count(y) from t").fetchone() == (9,)
    a.execute("create view v as select x + 1 z from t"); assert rows(b, "select max(z) from v") == [10]
    # A result that is still being read while the table changes.
    b.execute("create table big as select range x from range(3000000)")
    got = a.execute("select x from big"); first = got.fetchmany(10)
    b.execute("drop table big"); b.execute("checkpoint")
    assert len(first) + len(got.fetchall()) == 3000000
    fails(a, "from big", "does not exist")
    a.execute("drop table t"); fails(b, "from t", "does not exist")
    # A file that is moved away can still be read, but not changed.
    a.execute("create table t as select 1 x")
    assert rows(b) == [1]
    os.rename(db, db + ".moved")
    assert rows(a) == [1]
    fails(a, "insert into t values (2)", "was moved or removed")
    os.rename(db + ".moved", db)
    a.execute("insert into t values (2)"); assert rows(b) == [1, 2]
    # Keys. What another program adds or removes counts at once, and what it has not committed does not.
    a.execute("create table k (id int primary key, n int)"); a.execute("insert into k select range, range from range(100000)")
    mistakes = lambda c: c.execute("select sum(mistakes) from check_indexes()").fetchone() == (0,)
    def twice(c, q):
        try: c.execute(q)
        except bloodyduck.IntegrityError as e: assert "uplicate key" in str(e), e
        else: raise AssertionError(f"{q} worked")
    twice(b, "insert into k values (77777, 0)")
    b.execute("insert into k values (100000, 1)"); twice(a, "insert into k values (100000, 2)")
    a.execute("delete from k where id = 5"); b.execute("insert into k values (5, 55)"); twice(a, "insert into k values (5, 0)")
    assert a.execute("select n from k where id = 5").fetchall() == [(55,)]
    a.execute("begin"); a.execute("update k set id = -1 where id = 7")
    assert b.execute("select id, n from k where id in (-1, 7)").fetchall() == [(7, 7)]
    a.execute("rollback"); a.execute("insert into k values (-1, 0)"); twice(b, "insert into k values (7, 0)")
    b.execute("insert into k values (7, 70), (200000, 1) on conflict do update set n = excluded.n")
    assert a.execute("select n from k where id = 7").fetchall() == [(70,)] and mistakes(a) and mistakes(b)
    b.execute("create index by_n on k(n)"); a.execute("insert into k values (300000, 123456)"); assert b.execute("select id from k where n = 123456").fetchall() == [(300000,)]
    a.execute("drop index by_n"); b.execute("checkpoint"); a.execute("insert into k values (300001, 123456)"); twice(b, "insert into k values (300001, 0)"); assert mistakes(b)
    a.close(); b.close()

def new_file_race(tmp):
    """Many programs that all make the same new file."""
    db = f"{tmp}/race.bdb"
    ps = [subprocess.Popen([DUCK, db, "-c", "create table if not exists t (x int)", "-c", f"insert into t values ({i})"], stderr=subprocess.PIPE, text=True) for i in range(12)]
    errors = [p.communicate()[1] for p in ps]
    assert not any(errors), errors
    assert shell(db, "select count(*), sum(x) from t") == [["12", "66"]]

def main():
    seconds, seed = float((sys.argv[1:] or ["20"])[0]), int((sys.argv[2:] or ["1"])[0])
    r, env = random.Random(seed), {**os.environ, "PYTHONPATH": str(ROOT / "python")}
    sys.path.insert(0, str(ROOT / "python"))
    with tempfile.TemporaryDirectory() as tmp:
        small_checks(f"{tmp}/small.bdb")
        for _ in range(3): new_file_race(tempfile.mkdtemp(dir=tmp))
        db, logs, all_, nr, killed = f"{tmp}/a.bdb", {}, {}, 0, 0
        shell(db, f"create table accounts as select range id, {MONEY} money from range({ACCOUNTS})", "create unique index by_id on accounts (id)", "create table moves (who int, n int, money int, note varchar, primary key (who, n))", "create index by_money on moves (money)")
        def start(kind):
            nonlocal nr
            nr += 1
            logs[nr] = f"{tmp}/{nr}.log"
            all_[nr] = kind, subprocess.Popen([sys.executable, __file__, kind, db, str(nr), str(seed * 1000 + nr)], env=env, stdout=open(logs[nr], "w"), stderr=open(logs[nr] + ".err", "w"))
        for kind in ["writer"] * 5 + ["reader"] * 3: start(kind)
        end = time.time() + seconds
        while time.time() < end:
            time.sleep(r.random() * .5)
            gone = [k for k, (_, p) in all_.items() if p.poll() is not None and p.returncode != -signal.SIGKILL]
            assert not gone, pathlib.Path(logs[gone[0]] + ".err").read_text()[-2000:]
            k = r.choice([k for k, (_, p) in all_.items() if p.poll() is None])
            all_[k][1].kill(); all_[k][1].wait(); killed += 1
            start(all_[k][0])
        for _, p in all_.values(): p.kill(); p.wait()
        told = {k: [int(x) for x in pathlib.Path(logs[k]).read_text().splitlines()[-1].split()] for k in all_ if pathlib.Path(logs[k]).read_text().endswith("\n")}
        assert shell(db, "select count(*), sum(mistakes) from check_indexes()") == [["3", "0"]]
        there = {int(w): int(n) for w, n in shell(db, "select who, count(*) from moves group by who")}
        for k, (n, _) in told.items():
            # The last one may be committed although nobody was told.
            if all_[k][0] == "writer": assert n <= there.get(k, 0) <= n + 1, f"writer {k} was told {n} commits, and {there.get(k, 0)} are there"
        assert shell(db, "select sum(money), count(*) from accounts") == [[str(ACCOUNTS * MONEY), str(ACCOUNTS)]]
        looks = sum(n for k, (n, _) in told.items() if all_[k][0] == "reader")
        again = sum(x[1] for x in told.values())
        assert looks > 20 and sum(there.values()) > 50, (looks, there)
        print(f"several ok: {sum(there.values())} commits by {len(there)} writers, {again} run again, {looks} looks, {killed} programs killed")

if __name__ == "__main__":
    if sys.argv[1:] and sys.argv[1] in ("writer", "reader"): {"writer": writer, "reader": reader}[sys.argv[1]](sys.argv[2], int(sys.argv[3]), int(sys.argv[4]))
    else: main()
