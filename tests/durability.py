#!/usr/bin/env python3
"""Changes survive reopening, and a process killed at any moment leaves a readable database."""
import os, pathlib, random, shutil, struct, subprocess, sys, tempfile, time
DUCK = os.environ.get("BLOODYDUCK") or str(pathlib.Path(__file__).resolve().parent.parent / "bin/bloodyduck")
def sql(db, *qs, ok=True):
    p = subprocess.run([DUCK, db, "-csv", *(x for q in qs for x in ("-c", q))], capture_output=True, text=True)
    assert (p.returncode == 0) == ok, p.stderr
    return [l.split(",") for l in p.stdout.splitlines()][1:]
def blocks(raw):
    """Where the newest version of a database file keeps its blocks: (table, column, start, size)."""
    _, at = max(struct.unpack_from("<QQ", raw, slot + 8) for slot in (0, 4096))
    def take(form):
        nonlocal at
        at += struct.calcsize(form)
        return struct.unpack_from(form, raw, at - struct.calcsize(form))
    def name():
        nonlocal at
        n, = take("<Q")
        at += n
        return raw[at - n : at].decode()
    out = []
    for _ in range(*take("<Q")):
        table, cols = name(), []
        for _ in range(*take("<Q")):
            cols.append(name())
            kind = take("<B")[0]
            if kind == 8: _, kind = take("<BB")
            if kind == 15: kind = take("<B")[0]
            if kind == 7: take("<BB")
            if kind in (9, 13):
                size, = take("<I")
                at += size
            take("<B")
        for _ in range(*take("<Q")):
            take("<Q")
            for c in cols: out.append((table, c, *take("<QQIBqqI")[:2]))
    return out
def expect(got, want): assert got == want, f"got {got}, want {want}"

def formats(raw): return {bytes(raw[slot : slot + 8]) for slot in (0, 4096) if raw[slot]}

# What wrote before-packing.bdb.
EVERY_KIND = [
    """create table t as select range as id, 7 as same, range * 1000 as wide, range * 5000000000 as huge, case when range % 2 = 0 then -9223372036854775807 else 9223372036854775807 end as ends, case when range % 9 = 0 then null else range % 200 end as some, range / 100.0::double as cents, (range * 3)::double as whole, sqrt(range::double) as root, range % 3 = 0 as flag, 'row ' || range || ' of the old format, ünï' as line, 'only one' as one, case when range % 5 = 0 then null else 'kind ' || (range % 4) end as kind, 'code ' || (range % 300) as code, (range * 1.25)::decimal(12,2) as price, date '1970-01-01' + (range * 40)::bigint as day, timestamp '2001-02-03 04:05:06' as at_time from range(700)""",
    "create table c as select 5 as five, null::bigint as gone from range(130000)",
]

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

    # So do files that the released 0.1.0 wrote, as its notes promise.
    shutil.copy(pathlib.Path(__file__).with_name("from-0.1.0.bdb"), f"{t}/released.bdb")
    released = [["2997", "4495491", "22477455.0", "44954.91", "400", "2397", "1200"]]
    check = "select count(*), sum(id), sum(d), sum(m), count(distinct dt), count(b), count_if(b) from t"
    expect(sql(f"{t}/released.bdb", check), released)
    sql(f"{t}/released.bdb", "alter table e add column c int default 7", "create view v as select count(*) n from t")
    expect(sql(f"{t}/released.bdb", "select e.*, n from e, v order by a"), [["1", "x", "7", "2997"], ["", "", "7", "2997"]])
    expect(sql(f"{t}/released.bdb", check), released)

    # So do files from before the packed blocks, which hold every kind of block of that format.
    old, new = f"{t}/packing.bdb", f"{t}/fresh.bdb"
    shutil.copy(pathlib.Path(__file__).with_name("before-packing.bdb"), old)
    sql(new, *EVERY_KIND)
    # One column at a time as well, because a few columns can be unpacked before the workers start.
    same = ["select * from t order by id", "select count(*), sum(five), count(gone) from c", "select sum(five) from c", "select count(gone) from c", "select five, count(*) from c group by five order by five"]
    was = pathlib.Path(old).read_bytes()
    assert formats(was) == {b"BDUCK001"} and formats(pathlib.Path(new).read_bytes()) == {b"BDUCK002"}
    for q in same: expect(sql(old, q), sql(new, q))
    assert pathlib.Path(old).read_bytes() == was, "reading changed the file"
    # The first save rewrites such a file, so that older programs refuse it instead of misreading it.
    sql(old, "insert into c values (6, 7)", "update t set code = 'x' where id = 3")
    sql(new, "insert into c values (6, 7)", "update t set code = 'x' where id = 3")
    assert formats(pathlib.Path(old).read_bytes()) == {b"BDUCK002"}
    for q in same: expect(sql(old, q), sql(new, q))
    # Files from a later version are refused with a reason.
    for name in (b"BDUCK010", b"BDUCK00B", b"BDUCK123"):
        later = bytearray(pathlib.Path(new).read_bytes())
        for slot in (0, 4096):
            if later[slot]: later[slot : slot + 8] = name
        pathlib.Path(f"{t}/later.bdb").write_bytes(later)
        p = subprocess.run([DUCK, f"{t}/later.bdb", "-c", "select 1"], capture_output=True, text=True)
        assert p.returncode == 1 and "newer version" in p.stderr, p

    # Lists need a newer format, which a file only has while there is one in a table.
    lists = f"{t}/lists.bdb"
    sql(lists, "create table p as select range a from range(10)")
    assert formats(pathlib.Path(lists).read_bytes()) == {b"BDUCK002"}
    sql(lists, "create temp table x as select [1] l", "insert into p values (10)")
    assert formats(pathlib.Path(lists).read_bytes()) == {b"BDUCK002"}
    sql(lists, "create table t as select range id, case when range % 7 = 0 then null else range(range % 5) end l, [['é', 'a' || range % 900], null] n, [range / 4, null]::decimal(12,2)[] d, [range % 2 = 0] b from range(130000)")
    check = "select count(*), count(l), sum(list_sum(l)), sum(len(n)), max(n), max(d), count(distinct l), sum(list_sum(d)) from t"
    want = [["130000", "111428", "222859", "260000", '"[[é', ' a99]', ' NULL]"', '"[32499.75', ' NULL]"', "5", "2112483750.00"]]
    expect(sql(lists, check), want)
    assert b"BDUCK004" in formats(pathlib.Path(lists).read_bytes())
    sql(lists, "update t set l = [id, 1] where id < 3", "delete from t where id >= 3", "insert into t values (9, [], [[]], null, null)", "checkpoint")
    expect(sql(lists, "select id, len(l), list_sum(l), len(n), d is null, b from t order by id"), [["0", "2", "1", "2", "false", "[true]"], ["1", "2", "2", "2", "false", "[false]"], ["2", "2", "3", "2", "false", "[true]"], ["9", "0", "", "1", "true", ""]])
    sql(lists, "alter table p add column z int[] default [1, 2]")
    expect(sql(lists, "select count(*), sum(len(z)) from p"), [["11", "22"]])
    sql(lists, "drop table t", "alter table p drop column z", "checkpoint", "checkpoint")
    assert formats(pathlib.Path(lists).read_bytes()) == {b"BDUCK002"}
    sql(lists, "create table c as select range id, [range % 300, null] l, ['x' || range % 50] s from range(5000)")

    # So do structs.
    structs = f"{t}/structs.bdb"
    sql(structs, "create table p as select range a from range(10)", "create temp table x as select {'a': 1} s", "insert into p values (10)")
    assert formats(pathlib.Path(structs).read_bytes()) == {b"BDUCK002"}
    sql(structs, "create table t as select range id, case when range % 7 = 0 then null else {'n': range % 1000, 'My name': 'é' || range % 50, 'in': {'d': (range / 4)::decimal(12,2), 'l': [range % 3, null]}} end s, [{'k': range % 5}, null] l, (range, 'x') r from range(130000)")
    check = "select count(*), count(s), sum(s.n), max(s.\"My name\"), sum(s['in'].d), sum(list_sum(s['in'].l)), sum(l[1].k), count(distinct l), max(r)::varchar <> '' , count(distinct s) from t"
    want = [["130000", "111428", "55658858", "é9", "1810695714.50", "111428", "260000", "5", "true", "111428"]]
    expect(sql(structs, check), want)
    assert b"BDUCK005" in formats(pathlib.Path(structs).read_bytes())
    sql(structs, "update t set s = struct_update(s, n := 5) where id < 3", "delete from t where id >= 3", "insert into t values (9, {'n': 1, 'My name': null, 'in': null}, [], null)", "checkpoint")
    expect(sql(structs, "select id, s.n, s.\"My name\", s['in'].d, len(l), r is null from t order by id"), [["0", "5", "", "", "2", "false"], ["1", "5", "é1", "0.25", "2", "false"], ["2", "5", "é2", "0.50", "2", "false"], ["9", "1", "", "", "0", "true"]])
    sql(structs, "alter table p add column z struct(a int[], b varchar) default {'a': [1, 2], 'b': 'x'}")
    expect(sql(structs, "select count(*), sum(len(z.a)), min(z.b) from p"), [["11", "22", "x"]])
    sql(structs, "drop table t", "alter table p drop column z", "checkpoint", "checkpoint")
    assert formats(pathlib.Path(structs).read_bytes()) == {b"BDUCK002"}
    sql(structs, "create table c as select range id, {'a': range % 300, 'b': 'x' || range % 50} s, [{'q': range}] l from range(5000)")

    # And so does JSON, also inside of lists and structs.
    docs = f"{t}/json.bdb"
    sql(docs, "create table p as select range a from range(10)", "create temp table x as select '1'::json s")
    assert formats(pathlib.Path(docs).read_bytes()) == {b"BDUCK002"}
    sql(docs, "create table t as select range id, case when range % 7 = 0 then null else json_object('n', range % 1000, 'é', [range / 4, null]) end j, [to_json(range % 3), null] l, {'q': to_json('t' || range % 50)} s from range(130000)")
    check = "select count(*), count(j), sum((j->>'n')::int), count(distinct l), max(s.q->>'$'), min(typeof(j)) from t"
    expect(sql(docs, check), [["130000", "111428", "55658858", "3", "t9", "JSON"]])
    assert b"BDUCK006" in formats(pathlib.Path(docs).read_bytes())
    sql(docs, "update t set j = {'x': id} where id < 2", "delete from t where id >= 3", "insert into t values (9, 'null', null, null)", "alter table p add column z json default '[1]'", "checkpoint")
    expect(sql(docs, "select id, j, l[1] from t order by id"), [["0", '"{""x"":0}"', "0"], ["1", '"{""x"":1}"', "1"], ["2", '"{""n"":2', '""é"":[0.5', 'null]}"', "2"], ["9", "null", ""]])
    expect(sql(docs, "select count(*), max(z) from p"), [["10", "[1]"]])
    sql(docs, "drop table t", "alter table p drop column z", "checkpoint", "checkpoint")
    assert formats(pathlib.Path(docs).read_bytes()) == {b"BDUCK002"}
    sql(docs, "create table c as select range id, to_json({'a': range % 300}) j, [to_json(range % 9)] l from range(5000)")

    # And DECIMALs with more than 18 digits, whose values take 128 bits only where they have to.
    long = f"{t}/long.bdb"
    sql(long, "create table p as select range a from range(10)", "create temp table x as select 1::decimal(38,2) m")
    assert formats(pathlib.Path(long).read_bytes()) == {b"BDUCK002"}
    sql(long, "create table t as select range id, case when range % 7 = 0 then null else (range - 65000)::decimal(38,1) * 123456789012345678901.5 end::decimal(38,2) m, range::decimal(38,3) small, case when range < 100 then range else 1000000000000000000000000000000::decimal(38,0) + range end::decimal(38,0) some, [(range - 5)::decimal(38,2) * 1000000000000000000000, null] l, {'d': -range::decimal(38,0) * 99999999999999999999999} s from range(130000)")
    check = "select count(*), count(m), sum(m), min(m), max(m), sum(small), min(some), max(some), max(l[1]), min(s.d), count(distinct m) from t"
    want = [["130000", "111428", "-4585432057496543205759513.00", "-8024567829013456782918598.50", "8024567829013456782918598.50", "8449935000.000", "0", "1000000000000000000000000129999", "129994000000000000000000000.00", "-12999899999999999999999870001", "111428"]]
    expect(sql(long, check), want)
    assert b"BDUCK007" in formats(pathlib.Path(long).read_bytes())
    sql(long, "update t set m = -m where id < 3", "delete from t where id >= 3", "insert into t values (9, 99999999999999999999999999999999999.99, 0, -5, [], null)", "alter table p add column z decimal(38,0) default 12345678901234567890123456789", "checkpoint")
    expect(sql(long, "select id, m, some, l[1], s.d from t order by id"), [["0", "", "0", "-5000000000000000000000.00", "0"], ["1", "8024567829013456782918598.50", "1", "-4000000000000000000000.00", "-99999999999999999999999"],
        ["2", "8024444372224444437239697.00", "2", "-3000000000000000000000.00", "-199999999999999999999998"], ["9", "99999999999999999999999999999999999.99", "-5", "", ""]])
    expect(sql(long, "select sum(z) from p"), [["123456789012345678901234567890"]])
    sql(long, "drop table t", "alter table p drop column z", "checkpoint", "checkpoint")
    assert formats(pathlib.Path(long).read_bytes()) == {b"BDUCK002"}
    sql(long, "create table c as select range id, range::decimal(38,0) * 1234567890123456789012 m, [range::decimal(30,2)] l from range(5000)")

    # And binary data, times, intervals, maps and time zones, also inside of others.
    kinds = f"{t}/kinds.bdb"
    sql(kinds, "create table p as select range a from range(10)", "create temp table x as select time '10:00' c")
    assert formats(pathlib.Path(kinds).read_bytes()) == {b"BDUCK002"}
    sql(kinds, "create table t as select range id, case when range % 7 = 0 then null else encode('é' || range % 1000) end b, time '00:00:01' + to_seconds(range % 80000) c, to_months((range % 5)::int) + to_microseconds(-range) x, map([range, range % 3 - 5], ['v' || range % 50, null]) m, timestamptz '2024-01-01 00:00:00+00' + to_seconds(range * 400) z, [{'k': time '12:00', 'v': ['\\xFF'::blob]}] n from range(130000)")
    check = "select count(*), sum(octet_length(b)), max(c), max(x)::varchar, max(epoch(z))::int, sum(cardinality(m)), count(distinct m[id]), min(hex(n[1].v[1])), count(distinct b) from t"
    want = [["130000", "544885", "22:13:20", "4 months -00:00:00.000004", "1756066800", "260000", "50", "FF", "1000"]]
    expect(sql(kinds, check), want)
    assert b"BDUCK008" in formats(pathlib.Path(kinds).read_bytes())
    sql(kinds, "update t set m = map([1], [id]), x = x * 2 where id between 1 and 2", "delete from t where id >= 3", "insert into t values (9, '\\x00', '24:00', interval '-1 day', map([], []), '1970-01-01 00:00:00+00', null)", "checkpoint")
    expect(sql(kinds, "select id, hex(b), c, x, m, epoch(z), len(n) from t order by id"), [["0", "", "00:00:01", "00:00:00", '"{0=v0', ' -5=NULL}"', "1704067200.0", "1"], ["1", "C3A931", "00:00:02", "2 months -00:00:00.000002", "{1=1}", "1704067600.0", "1"],
        ["2", "C3A932", "00:00:03", "4 months -00:00:00.000004", "{1=2}", "1704068000.0", "1"], ["9", "00", "24:00:00", "-1 day", "{}", "0.0", ""]])
    sql(kinds, "alter table p add column z interval default '2 days'")
    expect(sql(kinds, "select count(*), max(z) from p"), [["10", "2 days"]])
    sql(kinds, "drop table t", "alter table p drop column z", "checkpoint", "checkpoint")
    assert formats(pathlib.Path(kinds).read_bytes()) == {b"BDUCK002"}
    sql(kinds, "create table c as select range id, encode('b' || range % 300) b, time '00:00' + to_seconds(range) c, to_days(range::int) x, map([range], ['x']) m, to_timestamp(range) z from range(5000)")

    # A damaged block is reported, never returned as data.
    rnd, flips = random.Random(5), 0
    sql(new, "insert into t select t.* from t, range(20)")
    for file, table in ((new, "t"), (new, "c"), (lists, "c"), (structs, "c"), (docs, "c"), (long, "c"), (kinds, "c"), (f"{t}/before.bdb", "t")):
        if not pathlib.Path(file).exists(): shutil.copy(pathlib.Path(__file__).with_name("before-packing.bdb"), file)
        raw = pathlib.Path(file).read_bytes()
        for name, col, at, size in blocks(raw):
            if name != table: continue
            for _ in range(3):
                bad = bytearray(raw)
                bad[at + rnd.randrange(size)] ^= 1 << rnd.randrange(8)
                pathlib.Path(f"{t}/bad.bdb").write_bytes(bad)
                p = subprocess.run([DUCK, f"{t}/bad.bdb", "-c", f"select min({col}) from {table}"], capture_output=True, text=True)
                assert p.returncode == 1 and "damaged" in p.stderr, (table, col, p)
                flips += 1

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

    # The same with transactions: one key moves from table a to table b, and both must agree on it.
    db = f"{t}/m.bdb"
    sql(db, "create table a as select range k from range(130000)", "create table b as select k from a where k < 0")
    moved, cut = 0, 0
    for i in range(60):
        p = subprocess.Popen([DUCK, db, *(x for k in range(moved, moved + 3) for x in ("-c", "begin", "-c", f"insert into b values ({k})", "-c", f"delete from a where k = {k}", "-c", "commit"))], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(rnd.uniform(0, 0.06))
        p.kill(); cut += p.wait() != 0
        (n, lo), (m, hi) = [(int(x), int(y or -1)) for x, y in sql(db, "select count(*), min(k) from a union all select count(*), max(k) from b")]
        assert n + m == 130000 and lo == m == hi + 1 and moved <= m <= moved + 3, (i, n, lo, m, hi, moved)
        moved = m
    # Without COMMIT nothing is kept, however the program ends.
    assert "not committed" in subprocess.run([DUCK, db, "-c", "begin", "-c", "delete from a"], capture_output=True, text=True).stderr
    sql(db, "begin; delete from b; select nosuch", ok=False)
    expect(sql(db, "select count(*) from a union all select count(*) from b"), [[str(130000 - moved)], [str(moved)]])
    # What came before the transaction is.
    sql(db, "create table c as select 1 x", "begin", "insert into c values (2)", "select nosuch", ok=False)
    expect(sql(db, "select * from c"), [["1"]])
    p = subprocess.run([DUCK, db, "-readonly", "-c", "begin; insert into c values (2); commit"], capture_output=True, text=True)
    assert p.returncode == 1 and "read-only" in p.stderr and "rolled back" in p.stderr, p
    print(f"transactions ok: {cut} of 60 writers killed mid-run, {moved} commits landed")
    print(f"durability ok: {killed} of 60 writers killed mid-run, {seen} updates landed, {flips} damaged blocks found")
