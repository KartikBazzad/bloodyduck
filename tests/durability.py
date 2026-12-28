#!/usr/bin/env python3
"""Changes survive reopening, and a process killed at any moment leaves a readable database."""
import pathlib, random, shutil, subprocess, sys, tempfile, time
DUCK = str(pathlib.Path(__file__).resolve().parent.parent / "bin/bloodyduck")
def sql(db, *qs, ok=True):
    p = subprocess.run([DUCK, db, "-csv", *(x for q in qs for x in ("-c", q))], capture_output=True, text=True)
    assert (p.returncode == 0) == ok, p.stderr
    return [l.split(",") for l in p.stdout.splitlines()][1:]
def expect(got, want): assert got == want, f"got {got}, want {want}"

with tempfile.TemporaryDirectory() as t:
    db = f"{t}/a.bdb"
    sql(db, "create table t as select range a, 'v' || (range % 5) b, range / 4 c from range(300000)")
    expect(sql(db, "select count(*), sum(a), count(distinct b), sum(c) from t"), [["300000", "44999850000", "5", "11249962500.0"]])
    sql(db, "delete from t where a % 3 = 0")
    sql(db, "update t set b = 'new', a = a + 1 where a < 100")
    sql(db, "insert into t values (-1, null, null), (-2, '', 0.5)")
    expect(sql(db, "select count(*), sum(a), count(b) from t"), [["200002", "30000000063", "200001"]])
    expect(sql(db, "select count(*) from t where b = 'new'"), [["66"]])
    for i in range(30): sql(db, f"insert into t values ({1000000 + i}, 'small', {i})")
    expect(sql(db, "select count(*), max(a), sum(c) from t where b = 'small'"), [["30", "1000029", "435.0"]])
    size = pathlib.Path(db).stat().st_size
    sql(db, "checkpoint")
    assert pathlib.Path(db).stat().st_size < size, "checkpoint did not shrink the file"
    expect(sql(db, "select count(*), sum(a) from t"), [["200032", str(30000000063 + 30 * 1000000 + 435)]])
    sql(db, "insert into t values (1, 'x')", ok=False)
    sql(db, "drop table t", "create table u (x bigint not null)")
    expect(sql(db, "show tables"), [["u", "0"]])

    # Every type survives, and so do files written before DECIMAL existed.
    sql(db, "create table d (a decimal(15,2), b decimal(4,4), c decimal(38,10) not null)", "insert into d values (1.255, -.5, 3), (null, null, -0.0000000001)", "checkpoint")
    expect(sql(db, "select * from d"), [["1.26", "-.5000", "3.0000000000"], ["", "", "-0.0000000001"]])
    expect(sql(db, "select a * 2 from d where b < 0"), [["2.52"]])
    shutil.copy(pathlib.Path(__file__).with_name("before-decimal.bdb"), f"{t}/old.bdb")
    want = [["1", "1.5", "duck", "2024-01-31", "2024-01-31 10:20:30", "true"], ["-2", "0.1", "\"\"", "1969-12-31", "1999-12-31 00:00:00", "false"], [""] * 6]
    expect(sql(f"{t}/old.bdb", "select * from t"), want)
    sql(f"{t}/old.bdb", "create table n as select a, b::decimal(5,2) d from t")
    expect(sql(f"{t}/old.bdb", "select * from n"), [["1", "1.50"], ["-2", "0.10"], ["", ""]])
    expect(sql(f"{t}/old.bdb", "select * from t"), want)

    # A damaged block is reported, never returned as data.
    sql(db, "insert into u select range from range(200000)")
    raw = bytearray(pathlib.Path(db).read_bytes())
    at = raw.rfind(b"\x10\x27\x00\x00\x11\x27\x00\x00")
    assert at > 0
    raw[at] ^= 1
    pathlib.Path(f"{t}/bad.bdb").write_bytes(raw)
    p = subprocess.run([DUCK, f"{t}/bad.bdb", "-c", "select sum(x) from u"], capture_output=True, text=True)
    assert p.returncode == 1 and "damaged" in p.stderr, p

    # Kill writers at random moments. Each save adds one table-wide step, so the sum tells which one we see.
    db = f"{t}/k.bdb"
    sql(db, "create table k as select 0 step, range r from range(150000)")
    rnd, seen, killed = random.Random(7), 0, 0
    for i in range(60):
        p = subprocess.Popen([DUCK, db, "-c", "update k set step = step + 1", "-c", "checkpoint" if i % 4 == 0 else "select 1"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(rnd.uniform(0, 0.03))
        p.kill(); killed += p.wait() != 0
        n, lo, hi, s = map(int, sql(db, "select count(*), min(step), max(step), sum(r) from k")[0])
        assert n == 150000 and lo == hi and s == 11249925000 and seen <= lo <= seen + 1, (i, n, lo, hi, s, seen)
        seen = lo
    print(f"durability ok: {killed} of 60 writers killed mid-run, {seen} updates landed")
