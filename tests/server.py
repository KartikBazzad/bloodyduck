#!/usr/bin/env python3
"""Tests `bloodyduck serve` with a client that is part of these tests, `wire.py`.

server.py talk            what clients say and what comes back: logins, statements, values, COPY, cursors, stopping
server.py tools           what psql, SQLAlchemy and the drivers of other languages ask, also about CHECK, foreign keys and sequences
server.py answers [I N]   every query of tests/sql through the server, as text and in binary, against the shell
server.py crowd [SECONDS] many connections, some of them killed, and the end of the server
server.py odd N SEED      messages with mistakes in them
"""
import base64, contextlib, json, math, os, pathlib, random, re, signal, struct, subprocess, sys, tempfile, threading, time
from concurrent.futures import ThreadPoolExecutor
from wire import Client, Closed, Refused
ROOT = pathlib.Path(__file__).resolve().parent.parent
DUCK = os.environ.get("BLOODYDUCK") or str(ROOT / "bin/bloodyduck")
FOLDER = tempfile.TemporaryDirectory()


class Server:
    def __init__(self, *flags, path=None, env={}, quiet=False):
        self.path = path or f"{FOLDER.name}/{random.randrange(1 << 40)}.bdb"
        self.p = subprocess.Popen([DUCK, "serve", "-port", "0", *flags, self.path], cwd=ROOT, stderr=subprocess.PIPE, text=True, env={**os.environ, "TZ": "UTC", **env})
        line = self.p.stderr.readline()
        assert " serves " in line, line + self.p.stderr.read()
        self.port, self.quiet, self.said = int(line.rsplit(":", 1)[1]), quiet, []
        threading.Thread(target=lambda: self.said.extend(self.p.stderr), daemon=True).start()

    def open(self, **how): return Client(self.port, **how)

    def end(self, how=signal.SIGTERM):
        t = time.time()
        self.p.send_signal(how)
        assert self.p.wait(20) == 0
        if not self.quiet: assert not self.said, self.said
        return time.time() - t

    def __enter__(self): return self

    def __exit__(self, kind, *_):
        if kind is None: self.end()
        else: self.p.kill(); print("The server said:", *self.said)


def refused(code, f, *a, **k):
    try: r = f(*a, **k)
    except Refused as e:
        assert e.code == code, f"{e} instead of {code}"
        return e
    raise AssertionError(f"{a} should fail with {code}, but gave {r}")

def closed(f, *a, **k):
    try: f(*a, **k)
    except (Closed, ConnectionError, Refused): return
    raise AssertionError("the connection should have been closed")

# ---------------------------------------------------------------- talk

def greetings():
    with Server() as s:
        c = s.open(user="Zoë", options="-c timezone=Asia/Tokyo --statement_timeout=5s", application_name="tests")
        assert c.ask("select current_user, current_setting('timezone')") == [("Zoë", "Asia/Tokyo")]
        assert c.ask("show statement_timeout") == [("5s",)] and c.ask("show application_name") == [("tests",)]
        assert c.settings["server_version"] == "16.0" and c.settings["TimeZone"] == "Asia/Tokyo" and c.settings["integer_datetimes"] == "on"
        c.close()
        # Clients that would like TLS or Kerberos first hear that there is neither.
        for code in (80877103, 80877104):
            c = s.open(login=False)
            c.s.sendall(struct.pack(">II", 8, code))
            assert c.take(1) == b"N"
            c.start("tester")
            assert c.ask("select 1") == [("1",)]
            c.close()
        # Version 3.2 of the protocol, with an option: the server says that it speaks 3.0 and goes on.
        c = s.open(login=False)
        body = struct.pack(">I", 196610) + b"user\0me\0_pq_.new\0on\0\0"
        c.s.sendall(struct.pack(">I", len(body) + 4) + body)
        k, m = c.next()
        assert k == b"v" and m == struct.pack(">II", 196608, 1) + b"_pq_.new\0", (k, m)
        while c.next()[0] != b"Z": pass
        c.close()
        # Version 2, and something that is no client at all.
        for hello in (struct.pack(">II", 8, 131072), b"GET / HTTP/1.1\r\n\r\n", struct.pack(">I", 3), b"\0" * 50):
            c = s.open(login=False)
            c.s.sendall(hello)
            closed(lambda: [c.results() for _ in range(3)])
        # One that leaves before it said anything.
        s.open(login=False).s.close()
        assert s.open().ask("select 'still here'") == [("still here",)]

def passwords():
    secret = f"{FOLDER.name}/secret"
    pathlib.Path(secret).write_text("quack quack quack\n")
    for how in ({"flags": ("-password-file", secret)}, {"flags": (), "env": {"BLOODYDUCK_PASSWORD": "quack quack quack"}}):
        with Server(*how["flags"], env=how.get("env", {})) as s:
            c = s.open(password="quack quack quack")
            assert c.ask("select 1") == [("1",)]
            for wrong in ("quack", "", "Quack quack quack", "quack quack quack "): refused("28P01", s.open, password=wrong)
            # Who does not log in gets nothing else either.
            for m in (b"Q" + struct.pack(">I", 13) + b"select 1\0", b"p" + struct.pack(">I", 5) + b"\0", b"p" + struct.pack(">I", 30) + b"SCRAM-SHA-256\0" + struct.pack(">I", 8) + b"n,,n=,r="):
                c = s.open(login=False)
                body = struct.pack(">I", 196608) + b"user\0me\0\0"
                c.s.sendall(struct.pack(">I", len(body) + 4) + body)
                assert c.next()[0] == b"R"
                c.s.sendall(m)
                k, m = c.next()
                assert k == b"E" or m[:4] == struct.pack(">I", 11), (k, m)
                if k == b"R": c.s.sendall(b"p" + struct.pack(">I", 11) + b"c=biws,"); k, m = c.next(); assert k == b"E"
                closed(c.next)
    for flags, words in ((("-listen", "0.0.0.0"), "password"), (("-listen", "nowhere"), "not an address"), (("-port", "99999"), "port"), (("-connections", "0"), "connections"), (("-what",), "-what")):
        p = subprocess.run([DUCK, "serve", *flags, f"{FOLDER.name}/x.bdb"], capture_output=True, text=True, timeout=20, env={**os.environ, **({"BLOODYDUCK_PASSWORD": "quack quack"} if "nowhere" in flags else {})})
        assert p.returncode != 0 and words in p.stderr.lower(), (flags, p.stderr)

def statements():
    with Server() as s:
        c = s.open()
        r = c.all("select 42 as a, 'x' b; ; select 1 where false; create table t(a int, b varchar); insert into t values (1, 'one'), (2, null); update t set b = 'two' where a = 2; delete from t where a > 5; select * from t order by a")
        assert [x.tag for x in r] == ["SELECT 1", "SELECT 0", "CREATE TABLE", "INSERT 0 2", "UPDATE 1", "DELETE 0", "SELECT 2"], [x.tag for x in r]
        assert r[0].names == ["a", "b"] and r[0].oids == [20, 25] and r[-1].rows == [[b"1", b"one"], [b"2", b"two"]]
        assert [x.tag for x in c.all("")] == [""] and [x.tag for x in c.all(" -- nothing\n;")] == [""]
        assert c.all("insert into t values (3, 'three') returning a + 1 as n")[0].rows == [[b"4"]]
        # Statements that come together stand or fall together.
        refused("42P01", c.all, "insert into t values (9, 'nine'); select * from nothing")
        assert c.ask("select count(*) from t") == [("3",)] and c.state == "I"
        # After a mistake a transaction only takes ROLLBACK, or COMMIT which then does the same.
        c.all("begin; insert into t values (10, 'ten')")
        assert c.state == "T"
        refused("42703", c.all, "select nope from t")
        assert c.state == "E"
        refused("25P02", c.all, "select 1")
        assert c.all("commit")[0].tag == "ROLLBACK" and c.state == "I" and c.ask("select count(*) from t") == [("3",)]
        # Unless it goes back to a savepoint.
        c.all("begin; insert into t values (10, 'ten'); savepoint a; delete from t")
        refused("42703", c.all, "select nope from t")
        assert c.state == "E"
        refused("25P02", c.all, "release a")
        assert [x.tag for x in c.all("rollback to a")] == ["ROLLBACK"] and c.state == "T" and c.ask("select count(*) from t") == [("4",)]
        assert [x.tag for x in c.all("savepoint \"B b\"; insert into t values (11, ''); release savepoint \"B b\"; rollback work to savepoint a; release a")] == ["SAVEPOINT", "INSERT 0 1", "RELEASE", "ROLLBACK", "RELEASE"]
        refused("3B001", c.all, "rollback to a")
        assert c.state == "E" and c.all("rollback")[0].tag == "ROLLBACK" and c.ask("select count(*) from t") == [("3",)]
        for q in ("savepoint a", "rollback to a", "release a", "select 1; savepoint a"): refused("25P01", c.all, q); assert c.state == "I"
        c.all("start transaction isolation level serializable read only")
        refused("25006", c.all, "delete from t")
        c.all("rollback")
        for q in ("commit", "rollback", "end", "abort"): c.all(q)
        # Where the mistake is, counted in characters.
        for q, code, place in (("select 'ü', 1 +", "42601", None), ("selec 1", "42601", "1"), ("select 'ü' x y z", "42601", None), ("select * from nope", "42P01", None), ("select nope()", "42883", None), ("select 1/0 + 'a'::int", "22P02", None), ("create table t(a int)", "42P07", None), ("select 'x", "42601", None)):
            e = refused(code, c.all, q)
            assert place is None or e.place == place, (q, e.place)
        # Keys
        tags = [x.tag for x in c.all("""create table k(id int primary key, n int not null); create index by_n on k(n); insert into k values (1, 1), (2, 2);
            insert into k values (2, 5), (3, 3) on conflict do nothing; insert into k values (2, 5), (4, 4) on conflict (id) do update set n = excluded.n;
            merge into k using (values (1, 7), (9, 9)) v(id, n) on k.id = v.id when matched then update set n = v.n when not matched then insert values (v.id, v.n); with x as (select 1 as id) delete from k where id in (from x); with recursive x(id) as (select 8 union all select id + 1 from x where id < 9), y as materialized (from x) insert into k select id, 0 from y on conflict do nothing; with x as (select 8 as id) select * from x; drop index by_n""")]
        assert tags == ["CREATE TABLE", "CREATE INDEX", "INSERT 0 2", "INSERT 0 1", "INSERT 0 2", "MERGE 2", "DELETE 1", "INSERT 0 1", "SELECT 1", "DROP INDEX"], tags
        assert c.ask("select * from k order by id") == [("2", "5"), ("3", "3"), ("4", "4"), ("8", "0"), ("9", "9")]
        for q, code in (("insert into k values (2, 1)", "23505"), ("update k set id = 3", "23505"), ("create unique index u on (select 1)", "42601"), ("insert into k values (null, 1)", "23502"), ("insert into k values (7, null)", "23502"), ("insert into k values (1, 1), (1, 2)", "23505"), ("insert into k values (1, 1) on conflict (n) do nothing", "42P10")):
            refused(code, c.all, q)
        # Another connection sees what is committed, and only that.
        d = s.open()
        c.all("begin; insert into t values (11, 'eleven')")
        assert d.ask("select count(*) from t") == [("3",)]
        c.all("commit")
        assert d.ask("select count(*) from t") == [("4",)]
        c.all("create temp table mine as select 1 as x")
        refused("42P01", d.all, "select * from mine")
        # Two writers: the one who began with an old version has to start again.
        c.all("begin"); d.all("begin")
        c.ask("select * from t"); d.ask("select * from t")
        c.all("update t set b = 'c' where a = 1"); c.all("commit")
        refused("40001", d.all, "update t set b = 'd' where a = 1")
        d.all("rollback")
        # The shell can use the file at the same time.
        out = subprocess.run([DUCK, s.path, "-csv", "-c", "insert into t values (12, 'shell')", "-c", "select count(*) from t"], capture_output=True, text=True, env={**os.environ, "TZ": "UTC"})
        assert out.stdout.split()[-1] == "5" and c.ask("select b from t where a = 12") == [("shell",)], out

def settings():
    with Server() as s:
        c = s.open()
        c.all("set timezone = 'America/New_York'")
        assert c.settings["TimeZone"] == "America/New_York" and c.ask("select '2024-07-01 12:00:00+00'::timestamptz") == [("2024-07-01 08:00:00-04",)]
        c.all("set time zone 'UTC'; set statement_timeout to '1500ms'; set datestyle = iso, mdy; set names 'utf8'; set my.own = 3; set session characteristics as transaction read write")
        assert c.ask("show time zone") == [("UTC",)] and c.ask("show statement_timeout") == [("1500ms",)] and c.ask("show transaction isolation level") == [("repeatable read",)]
        c.all("reset statement_timeout; reset all; discard all")
        assert c.ask("show statement_timeout") == [("0",)] and len(c.ask("show all")) > 30
        for q in ("set nothing = 1", "show nothing", "set server_version = '9'", "set timezone = 'Mars/Base'", "set client_encoding = 'latin1'", "set statement_timeout = 'soon'"):
            try: c.all(q)
            except Refused: continue
            raise AssertionError(q)
        refused("42501", c.all, "set memory_limit = '1TB'")

def values():
    """Values go in and come out, as text and in binary."""
    with Server() as s:
        c = s.open()
        us = lambda *a: struct.pack(">q", *a)
        for oid, text, raw in ((20, "-5", us(-5)), (21, "7", struct.pack(">h", 7)), (23, "-7", struct.pack(">i", -7)), (16, "t", b"\1"), (16, "f", b"\0"), (25, "äh", "äh".encode()), (1043, "", b""),
                (701, "1.5", struct.pack(">d", 1.5)), (700, "0.5", struct.pack(">f", .5)), (17, "\\x00ff41", b"\0\xffA"), (1082, "2024-02-29", struct.pack(">i", 8825)), (1082, "1969-12-31", struct.pack(">i", -10958)),
                (1083, "10:11:12.5", us(36672500000)), (1114, "2000-01-02 00:00:01", us(86401000000)), (1184, "2000-01-01 00:00:00+00", us(0)), (1186, "1 mon 2 days 00:00:03", struct.pack(">qii", 3000000, 2, 1)),
                (1700, "-12345.678", struct.pack(">hhhh4h", 3, 1, 0x4000, 3, 1, 2345, 6780, 0)[:14]), (1700, "0", struct.pack(">hhhh", 0, 0, 0, 0)), (1700, "100000000", struct.pack(">hhhhh", 1, 2, 0, 0, 1)), (114, '{"a": [1]}', b'{"a": [1]}'), (3802, '{"a": [1]}', b'\1{"a": [1]}'),
                (1016, "{1,NULL,3}", struct.pack(">iiIii", 1, 1, 20, 3, 1) + struct.pack(">iq", 8, 1) + struct.pack(">i", -1) + struct.pack(">iq", 8, 3)), (1009, '{a,"b c","d\\"e",NULL,"NULL"}', None), (1007, "{}", struct.pack(">iiI", 0, 0, 23))):
            seen = {}
            for form, given in ((0, text.encode()), (1, raw)):
                if given is None: continue
                c.parse("select $1 as v", oids=[oid]); c.bind([given], binary_in=form); c.execute()
                c.bind([given], binary_in=form, binary_out=True); c.describe(); c.execute()
                a, b = c.sync()
                seen[form] = (a.rows, b.rows, b.oids)
                assert a.rows == [[text.encode()]], (oid, form, a.rows, text)
            if len(seen) == 2: assert seen[0] == seen[1], (oid, seen)
            assert c.run("select $1 is null", None, oids=[oid]).rows == [[b"t"]]
        # Types that the client leaves open follow from the statement.
        c.all("create table t(a int, d date, n decimal(10,2), s varchar, l int[], z timestamptz, j json, f double, b boolean)")
        for q, want in (("select * from t where a = $1 and d < $2 and n >= $3 limit $4", [20, 1082, 1700, 20]), ("insert into t values ($1, $2, $3, $4, $5, $6, $7, $8, $9)", [20, 1082, 1700, 25, 1016, 1184, 114, 701, 16]),
                ("update t set s = $2, f = $3 where a in ($1, 5)", [20, 25, 701]), ("select $1::date + 1, $2 || 'x', coalesce($3, 5), case when $4 then 1 end", [1082, 25, 20, 16]), ("select $1", [25]), ("delete from t where d between $1 and $2", [1082, 1082]), ("select count(*) from t where s like $1 or s in ($2)", [25, 25])):
            c.parse(q, name="q"); c.describe("S", "q"); c.sync()
            assert c.params == want, (q, c.params, want)
            c.send(b"C", b"Sq\0"); c.sync()
        c.parse("insert into t values ($1, $2, $3, $4, $5, $6, $7, $8, $9)"); c.bind([b"1", b"2024-01-02", b"3.456", "s'\"\\".encode(), b"{1,2}", b"2024-01-01 05:30:00+05:30", b'{"k":1}', b"1e3", b"true"]); c.execute(); c.sync()
        assert c.ask("select * from t") == [("1", "2024-01-02", "3.46", "s'\"\\", "{1,2}", "2024-01-01 00:00:00+00", '{"k":1}', "1000", "t")], c.ask("select * from t")
        # What cannot be read is refused, and the connection goes on.
        for oid, form, given in ((20, 0, b"x"), (20, 1, b"\0"), (1082, 0, b"2024-13-01"), (1700, 1, b"\0\1"), (1700, 0, b"1.2.3"), (1016, 0, b"{1,2"), (1016, 1, b"\0\0\0\7"), (1184, 1, b"\0" * 7), (25, 0, b"\xff\xfe"), (17, 0, b"\\xzz"), (3802, 1, b"\2{}"), (16, 0, b"maybe"), (1186, 0, b"soon"), (114, 0, b"{")):
            c.parse("select $1 as v", oids=[oid]); c.bind([given], binary_in=form); c.describe(); c.execute()
            try: r = c.sync()
            except Refused as e: assert e.code[:2] in ("22", "08", "0A"), (oid, given, e)
            else: assert oid == 25 or oid == 114, (oid, given, r[0].rows)
            assert c.ask("select 1") == [("1",)]

def extended():
    with Server() as s:
        c = s.open()
        c.all("create table t(a int)")
        # A statement with a name is kept, and takes other values each time.
        c.parse("select range + $1::int as n from range(10)", name="many")
        for k in (0, 100):
            c.bind([str(k).encode()], name="many", portal="p"); c.execute("p", 4); c.execute("p", 4); c.execute("p", 4)
            r = c.sync()
            assert [x.tag for x in r] == ["more", "more", "SELECT 2"] and [int(v[0]) for x in r for v in x.rows] == list(range(k, k + 10)), [x.tag for x in r]
        refused("42P05", lambda: (c.parse("select 1", name="many"), c.sync()))
        assert c.ask("select 5") == [("5",)]
        c.send(b"C", b"Smany\0"); c.sync()
        refused("26000", lambda: (c.bind([b"1"], name="many"), c.sync()))
        refused("34000", lambda: (c.execute("nowhere"), c.sync()))
        refused("42601", lambda: (c.parse("select 1; select 2"), c.sync()))
        refused("08P01", lambda: (c.parse("select $1::int"), c.bind([]), c.sync()))
        # Without a Sync between them, statements are one transaction. After a mistake the rest is not even read.
        for bad in (False, True):
            for q in ("insert into t values (1)", "insert into t values ('x')" if bad else "insert into t values (2)", "insert into t values (3)"): c.parse(q); c.bind(); c.execute()
            if bad: refused("22P02", c.sync)
            else: assert [x.tag for x in c.sync()] == ["INSERT 0 1"] * 3
            assert c.ask("select count(*) from t") == [("3",)] and c.state == "I"
        # Flush: the answer comes without a Sync.
        c.parse("select 7"); c.bind(); c.execute(); c.send(b"H")
        assert [c.next()[0] for _ in range(4)] == [b"1", b"2", b"D", b"C"]
        c.sync()
        # So does a mistake, but nothing more until the Sync.
        c.parse("selec 7"); c.parse("select 8"); c.send(b"H")
        assert c.next()[0] == b"E"
        refused("25P01", lambda: (c.sync(), c.all("savepoint a")))
        # An OID is sent as one.
        c.parse("select $1::oid[], $2::oid, $3::int, $4::oid", oids=(0, 0, 0, 25)); c.describe("S"); c.sync()
        assert c.params == [1028, 26, 20, 25], c.params
        # Open values take the type of what they are compared with or written to.
        c.all("create table k(id bigint primary key, name text, seen date)")
        for q, types in (("insert into k values ($1, $2, $3) on conflict (id) do update set name = $4, seen = excluded.seen where k.id > $5 returning *", [20, 25, 1082, 25, 20]), ("update k set name = $1 from (select $2::int a) x where k.id = x.a and seen = $3", [25, 20, 1082]),
                         ("merge into k using (select $1::int a) x on k.id = x.a when matched and seen < $2 then delete when matched then update set name = $3 when not matched then insert values (x.a, $4, $5) returning merge_action, k.id", [20, 1082, 25, 25, 1082])):
            c.parse(q); c.describe("S"); c.sync()
            assert c.params == types, (q, c.params)
        upsert = "insert into k values ($1, $2, $3) on conflict (id) do update set name = excluded.name returning id, name"
        assert [c.run(upsert, 5, n, "2024-01-01").rows for n in ("a", "b")] == [[[b"5", b"a"]], [[b"5", b"b"]]] and c.ask("select * from k") == [("5", "b", "2024-01-01")]
        # How asyncpg asks about types: an array and what is in it.
        c.parse("with recursive typeinfo_tree(oid) as (select 1) select * from typeinfo_tree"); c.describe("S"); c.bind([b"{1016,20}"]); c.execute()
        r = c.sync()
        assert c.params == [1028] and [(x[0], x[2], x[5], x[6], x[10], x[12]) for x in r[-1].rows] == [(b"1016", b"_int8", b"20", b",", b"0", b"bigint"), (b"20", b"int8", b"0", None, b"0", b"-")], r[-1].rows
        # Rounds are not run to tell what comes out of them, neither for a statement nor for what is bound.
        c.parse("with recursive t(n) as (select 1::bigint union all select (select max(n) from t) + $1 from t where n < (select 3)) select * from t"); c.describe("S"); c.sync()
        assert c.params == [20], c.params
        c.parse("with recursive t(n) as (select 1::bigint union all select (select max(n) from t) + 1 from t where n < (select 3)) select * from t")
        c.bind(); c.describe(); c.send(b"H")
        while c.next()[0] != b"T": pass
        c.execute()
        assert c.sync()[-1].rows == [[b"1"], [b"2"], [b"3"]]
        # The columns that were told stay, whatever the table does.
        c.parse("select * from t", name="all"); c.describe("S", "all"); assert c.sync()[0].names == ["a"]
        # Cursors
        refused("25P01", c.all, "declare k cursor for select 1")
        c.all("begin; declare k no scroll cursor without hold for select * from range(5)")
        assert [len(c.ask(q)) for q in ("fetch k", "fetch 3 from k", "fetch next in k", "fetch all from k")] == [1, 3, 1, 0]
        # A cursor can be described, and closed, like a portal.
        c.describe("P", "k"); c.sync()
        c.all("close k")
        refused("34000", c.all, "fetch 1 from k")
        c.all("rollback")
        # DISCARD forgets them all, as does DEALLOCATE.
        c.all("deallocate all")
        refused("26000", lambda: (c.bind(name="all"), c.sync()))

def copies():
    with Server() as s:
        c = s.open()
        c.all("create table t(a int, b varchar, d date, l int[])")
        def put(sql, *parts, end=b"c"):
            c.send(b"Q", sql.encode() + b"\0")
            c.results(until=b"G")
            for p in parts: c.send(b"d", p)
            c.send(end, b"" if end == b"c" else b"no more\0")
            return c.results()[-1].tag
        rows = b"1\tone\t2024-01-01\t{1,2}\n2\t\\N\t\\N\t\\N\n3\ta\\tb\\\\c\\nd\t\\N\t{}\n4\t\t\\N\t\\N\n"
        for cut in (0, 1, 7, 30):  # A message can end anywhere.
            c.all("truncate t")
            assert put("copy t from stdin", *([rows] if cut == 0 else [rows[i:i + cut] for i in range(0, len(rows), cut)])) == "COPY 4"
            assert c.ask("select * from t order by a") == [("1", "one", "2024-01-01", "{1,2}"), ("2", None, None, None), ("3", "a\tb\\c\nd", None, "{}"), ("4", "", None, None)], c.ask("select * from t order by a")
        def get(sql): c.send(b"Q", sql.encode() + b"\0"); r = c.results(); return b"".join(r[-1].rows)
        assert get("copy t to stdout") == rows, get("copy t to stdout")
        assert get("copy (select a, b from t where a < 3 order by a) to stdout with (format csv, header, delimiter ';')") == b"a;b\n1;one\n2;\n"
        binary = get("copy t to stdout (format binary)")
        c.all("create table u as select * from t limit 0")
        assert put("copy u from stdin with (format binary)", binary[:50], binary[50:]) == "COPY 4" and get("copy u to stdout") == rows
        assert put("copy u(b, a) from stdin csv header", b"b,a\n\"x\"\"y\",7\n,8\n\"\",9\n") == "COPY 3"
        assert c.ask("select a, b from u where a > 5 order by a") == [("7", 'x"y'), ("8", None), ("9", "")]
        # What goes wrong leaves nothing behind, neither rows nor files.
        refused("22P02", put, "copy t from stdin", b"x\ty\t\\N\t\\N\n")
        refused("57014", put, "copy t from stdin", b"9\ty\t\\N\t\\N\n", end=b"f")
        refused("08P01", put, "copy t from stdin (format binary)", binary[:60])
        refused("42P01", c.all, "copy nothing from stdin")
        assert c.ask("select count(*) from t") == [("4",)]
        d = s.open()
        d.send(b"Q", b"copy t from stdin\0"); d.results(until=b"G"); d.send(b"d", rows * 1000); d.s.close()
        # Many rows, both ways
        big = b"".join(b"%d\trow %d\t2024-01-01\t{%d}\n" % (i, i, i) for i in range(200000))
        c.all("truncate t")
        assert put("copy t from stdin", *[big[i:i + 65536] for i in range(0, len(big), 65536)]) == "COPY 200000"
        assert sorted(get("copy t to stdout").split(b"\n")) == sorted(big.split(b"\n"))
        for _ in range(100):
            left = [f for f in os.listdir(FOLDER.name) if "sent" in f]
            if not left: break
            time.sleep(.05)
        assert not left, left

SLOW = "select sum(a.range * b.range % 7) from range(1000000) a, range(100000) b"

def stopping():
    with Server() as s:
        c, d = s.open(), s.open()
        def stopped(q, f, code="57014"):
            t = time.time()
            c.send(b"Q", q.encode() + b"\0")
            time.sleep(.2)
            f()
            refused(code, c.results)
            assert time.time() - t < 3, f"{q} went on for {time.time() - t:.1f} s"
            assert c.ask("select 1") == [("1",)]
        stopped(SLOW, c.stop)
        stopped("create table x as " + SLOW.replace("sum(a.range * b.range % 7)", "a.range"), c.stop)
        refused("42P01", c.all, "select * from x")
        # Another key stops nothing, and a wish that comes too late does not hit the next statement.
        real, c.key = c.key, c.key[:4] + bytes(4)
        c.send(b"Q", b"select sum(range) from range(300000000)\0"); c.stop(); time.sleep(.05); c.stop()
        assert c.results()[0].rows == [[b"44999999850000000"]]
        c.key = real
        for _ in range(20): c.stop()
        time.sleep(.2)
        assert c.ask("select 1") == [("1",)] and d.ask("select 1") == [("1",)]
        # A client that does not read what it asked for can still be stopped.
        c.send(b"Q", b"select range, repeat('x', 100) from range(100000000)\0"); time.sleep(.5); c.stop(); time.sleep(.2)
        refused("57014", c.results)
        # Nobody waits for the answer of a client that is gone, so its process ends within about a second.
        d = s.open()
        pid = int(d.ask("select pg_backend_pid()")[0][0])
        d.send(b"Q", SLOW.encode() + b"\0"); time.sleep(.1); d.s.close()
        time.sleep(3.5)
        assert pid not in [int(x) for x in subprocess.run(["ps", "-axo", "pid="], capture_output=True, text=True).stdout.split()], "still runs"
        d = s.open()
        c.all("set statement_timeout = '300ms'")
        t = time.time()
        refused("57014", c.all, SLOW)
        assert .25 < time.time() - t < 2
        c.all("reset statement_timeout")
        # Waiting for a lock ends too.
        c.all("create table t(a int)"); d.all("begin; insert into t values (1)"); c.all("set lock_timeout = '200ms'")
        t = time.time()
        refused("55P03", c.all, "insert into t values (2)")
        assert .15 < time.time() - t < 2
        c.all("set lock_timeout = '60s'")
        stopped("insert into t values (2)", c.stop)
        # After a mistake a transaction lets others go on, unless it can still go back to a savepoint.
        d.all("savepoint a")
        refused("42P01", d.all, "select 1 from nothing")
        c.all("set lock_timeout = '200ms'")
        refused("55P03", c.all, "insert into t values (2)")
        d.all("rollback to a; insert into t values (4); commit; delete from t; begin; insert into t values (1)")
        refused("42P01", d.all, "select 1 from nothing")
        c.all("insert into t values (2); delete from t")
        d.all("rollback; begin; insert into t values (1)")
        # When a client is gone, so are its transaction and its lock.
        d.s.close()
        c.all("insert into t values (3)")
        assert c.ask("select * from t") == [("3",)]

def fences():
    pathlib.Path(FOLDER.name, "secret.csv").write_text("a\n1\n")
    f = f"{FOLDER.name}/secret.csv"
    with Server() as s:
        c = s.open()
        c.all("create table t(a int)")
        for q in (f"select * from '{f}'", f"select * from read_csv('{f}')", f"select * from read_parquet('{f}')", f"select * from read_json('{f}')", f"select * from glob('{FOLDER.name}/*')", f"copy t from '{f}'", f"copy t to '{f}'", f"copy t to '{FOLDER.name}/out' (format parquet)", f"copy (select 1 a, 2 b) to '{FOLDER.name}/out' (format parquet, partition_by (a))",
                "set temp_directory = '/tmp'", f"create view v as select * from '{f}'; select * from v"):
            refused("42501", c.all, q)
        assert open(f).read() == "a\n1\n"
    with Server("-files") as s:
        assert s.open().ask(f"select * from '{f}'") == [("1",)]
    subprocess.run([DUCK, f"{FOLDER.name}/r.bdb", "-c", "create table t as select 1 a"], check=True, stdout=subprocess.DEVNULL)
    with Server("-readonly", path=f"{FOLDER.name}/r.bdb") as s:
        c = s.open()
        for q in ("insert into t values (2)", "create table u(a int)", "drop table t"): refused("25006", c.all, q)
        assert c.ask("select * from t") == [("1",)]
        c.all("create temp table u as select 5 x")
        assert c.ask("select * from u") == [("5",)]

# ---------------------------------------------------------------- tools

BIRDS = """create table birds(name varchar not null, "Wing Span" decimal(10,2) default 1.5, seen timestamptz, tags varchar[], s struct(a int));
create view big as select * from birds; create temp table scratch(a int)"""

def tools():
    with Server() as s:
        c = s.open()
        c.all(BIRDS)
        oid = c.ask("select 'birds'::regclass")[0][0]
        got = {}
        for f in ("psql", "tools"):
            text = re.sub(r"^--.*\n", "", (ROOT / f"tests/server/{f}.sql").read_text(), flags=re.M).replace("'OID'", f"'{oid}'")
            for q in re.split(r";\n", text):
                if not q.strip(): continue
                try: got[" ".join(q.split())] = c.ask(q)
                except Refused as e: raise AssertionError(f"{' '.join(q.split())[:300]}\n{e}")
        find = lambda *words: next(r for q, r in got.items() if all(w in q for w in words))
        assert find("IN ('r','p','')") == [("main", "birds", "table", "tester"), ("main", "scratch", "table", "tester")]
        assert [r[:5] for r in find('"Persistence"')] == [("main", "big", "view", "tester", "permanent"), ("main", "birds", "table", "tester", "permanent"), ("main", "scratch", "table", "tester", "temporary")]
        assert [r[:4] for r in find("a.attidentity")] == [("name", "text", None, "t"), ("Wing Span", "numeric(10,2)", "1.5", "f"), ("seen", "timestamp with time zone", None, "f"), ("tags", "text[]", None, "f"), ("s", "json", None, "f")]
        assert find("OPERATOR") == [(oid, "main", "birds")] and find("d.datname")[0][1:4] == ("tester", "UTF8", "libc")
        assert sorted(find("quote_ident(c.relname)")) == [("big", None), ("birds", None)] and find("nspowner") == [("main", "tester")]
        assert [r[:3] for r in find("AS identity_options")][:2] == [("name", "text", None), ("Wing Span", "numeric(10,2)", "1.5")]
        assert find("to_regtype") == [("numeric", "1700", "1231", "numeric", ",")]
        assert c.ask(f"select '{oid}'::regclass::oid::regclass, pg_get_viewdef('big'), 'integer'::regtype, 23::regtype, to_regclass('nope'), 'public.birds'::regclass = 'birds'::regclass, quote_ident('a \"b'), quote_literal('it''s'), current_catalog = current_database()") == [("birds", "select * from birds", "23", "integer", None, "t", '"a ""b"', "'it''s'", "t")]
        refused("42P01", c.all, "select 'nope'::regclass")
        # The number of a table is the same for everyone, and does not depend on other tables.
        c.all("drop view big")
        assert s.open().ask("select 'birds'::regclass::oid") == [(oid,)]
        # Every table of the catalog can be read.
        text = (ROOT / "src/pgcatalog.blood").read_text()
        names = re.findall(r'^    \("(pg_\w+)", "', text, re.M)
        assert len(names) > 40
        for n in names:
            if n[:14] != "pg_publication": c.ask(f"select * from pg_catalog.{n}")
        # Keys and indexes, as SQLAlchemy and psql look for them
        c.all("create table keyed(id bigint primary key, name text, a int, b int, unique(a, b)); create index by_name on keyed(name); create unique index by_b on keyed(b)")
        oid = c.ask("select 'keyed'::regclass::oid")[0][0]
        text = (ROOT / "tests/server/keys.sql").read_text().replace("'OID'", f"'{oid}'")
        primary, unique, indexes, below = (c.ask(q) for q in text.split(";\n")[:-1])
        assert primary == [(oid, "{id}", "keyed_id_pkey", None)] and unique == [(oid, "{a,b}", "keyed_a_b_key", None)], (primary, unique)
        assert [(r[1], r[2], r[3], r[4], r[6], r[-4], r[-1]) for r in indexes] == [("by_b", "t", "f", "0", "btree", "{b}", "{t}"), ("by_name", "f", "f", "0", "btree", "{name}", "{t}"), ("keyed_a_b_key", "t", "t", "0 0", "btree", "{a,b}", "{t,t}")], indexes
        assert [(r[0], r[1], r[2], r[6], r[7]) for r in below] == [("keyed_id_pkey", "t", "t", "PRIMARY KEY (id)", "p"), ("by_b", "f", "t", None, None), ("by_name", "f", "f", None, None), ("keyed_a_b_key", "f", "t", "UNIQUE (a, b)", "u")], below
        assert below[1][5] == "CREATE UNIQUE INDEX by_b ON main.keyed USING btree (b)", below
        # But a table of one's own with such a name goes first.
        c.all("create table pg_class(x int)")
        assert c.ask("select * from pg_class") == []

def rules():
    """CHECK, foreign keys and the numbers of SERIAL and IDENTITY, as clients see them."""
    with Server() as s:
        c = s.open()
        c.all("create table nest (id serial primary key, spot text); create table kid (id bigint generated always as identity (start with 7 increment by 2), nest int references nest (id) on delete cascade, age int constraint born check (age >= 0))")
        assert c.ask("insert into nest (spot) values ('oak'), ('elm') returning id") == [("1",), ("2",)]
        assert c.ask("insert into kid (nest, age) values (2, 3) returning id") == [("7",)] and c.ask("select lastval(), currval('nest_id_seq'), currval(pg_get_serial_sequence('kid', 'id'))") == [("7", "2", "7")]
        # A prepared statement uses up no number before it runs.
        for i in range(3): assert [tuple(r) for r in c.run("insert into kid (nest, age) values ($1, $2) returning id", "1", i).rows] == [(str(9 + 2 * i).encode(),)]
        refused("23514", c.run, "insert into kid (nest, age) values ($1, $2)", "1", "-5")
        # Each session has its own last number, and none gets one twice.
        d = s.open()
        refused("55000", d.all, "select currval('nest_id_seq')"); refused("55000", d.all, "select lastval()")
        assert d.ask("insert into nest (spot) values ('fir') returning id") == [("3",)] and c.ask("select currval('nest_id_seq'), nextval('nest_id_seq')") == [("2", "4")]
        for code, q in (("23514", "insert into kid (nest, age) values (1, -1)"), ("23503", "insert into kid (nest, age) values (9, 1)"), ("23502", "insert into nest values (null, 'x')"), ("23505", "insert into nest values (1, 'x')"), ("428C9", "insert into kid values (1, 1, 1)"),
                        ("2BP01", "drop table nest"), ("2BP01", "drop sequence nest_id_seq"), ("42P01", "select nextval('nothing')"), ("42830", "create table x (a int references kid (age))"), ("42P07", "create sequence nest_id_seq"), ("22003", "select setval('nest_id_seq', -4)")): refused(code, c.all, q)
        c.all("create sequence two maxvalue 2"); c.ask("select nextval('two'), nextval('two')"); refused("2200H", c.all, "select nextval('two')")
        for q, tag in (("create sequence a", "CREATE SEQUENCE"), ("alter sequence a restart with 5", "ALTER SEQUENCE"), ("drop sequence a", "DROP SEQUENCE"), ("alter table kid drop constraint born", "ALTER TABLE"), ("alter table kid add constraint born check (age >= 0)", "ALTER TABLE")): assert c.all(q)[-1].tag == tag, q
        ids = {w: c.ask(f"select '{n}'::regclass::oid")[0][0] for w, n in (("KID", "kid"), ("NEST", "nest"), ("SEQ", "kid_id_seq"))}
        got = []
        for q in re.sub(r"^--.*\n", "", (ROOT / "tests/server/rules.sql").read_text()).split(";\n")[:-1]:
            for w, n in ids.items(): q = q.replace(f"'{w}'", f"'{n}'")
            got.append(c.ask(q))
        key = "FOREIGN KEY (nest) REFERENCES nest(id) ON DELETE CASCADE"
        want = [[("t", "kid_nest_id_fkey", key, "kid")], [("kid_nest_id_fkey", "kid", key)], [("born", "CHECK ((age >= 0))")], [], [("bigint", "7", "1", str(2 ** 63 - 1), "2", "no", "1")], [("main.kid.id", "i")],
                [("kid", "kid_nest_id_fkey", key, "main", None)], [("kid", "born", "CHECK ((age >= 0))", None)]]
        for g, w in zip(got, want, strict=False): assert g == w, f"{g}\n{w}"
        assert sorted(got[-1]) == [("kid_id_seq",), ("nest_id_seq",), ("two",)], got[-1]
        # Columns as SQLAlchemy reads them
        q = next(q for q in (ROOT / "tests/server/tools.sql").read_text().split(";\n") if "AS identity_options" in q)
        kid, nest = (c.ask(q.replace("'birds'", f"'{t}'")) for t in ("kid", "nest"))
        assert kid[0][:4] == ("id", "bigint", None, "t") and json.loads(kid[0][-1]) == {"always": True, "start": 7, "increment": 2, "minvalue": 1, "maxvalue": 2 ** 63 - 1, "cache": 1, "cycle": False}, kid
        assert nest[0][:4] == ("id", "bigint", "nextval('nest_id_seq')", "t") and nest[0][-1] is None, nest
        assert c.ask("select relname, relchecks, relhastriggers from pg_class where relname in ('kid', 'nest') order by 1") == [("kid", "1", "t"), ("nest", "0", "t")]
        assert c.ask("select conname, contype, conkey, confkey, confdeltype, confrelid::regclass from pg_constraint where conrelid = 'kid'::regclass order by 1") == [("born", "c", "{3}", None, None, "-"), ("kid_nest_id_fkey", "f", "{2}", "{1}", "c", "nest")]
        # The tables of SQLAlchemy's tutorial, as it makes and fills them
        c.all("CREATE TABLE user_account (\n\tid SERIAL NOT NULL, \n\tname VARCHAR(30) NOT NULL, \n\tfullname VARCHAR, \n\tPRIMARY KEY (id)\n)\n\n")
        c.all("CREATE TABLE address (\n\tid SERIAL NOT NULL, \n\temail_address VARCHAR NOT NULL, \n\tuser_id INTEGER NOT NULL, \n\tPRIMARY KEY (id), \n\tFOREIGN KEY(user_id) REFERENCES user_account (id)\n)\n\n")
        assert c.run("INSERT INTO user_account (name, fullname) SELECT p0::VARCHAR, p1::VARCHAR FROM (VALUES ($1::VARCHAR, $2::VARCHAR, 0), ($3::VARCHAR, $4::VARCHAR, 1)) AS imp_sen(p0, p1, sen_counter) ORDER BY sen_counter RETURNING user_account.id, user_account.id AS id__1", "spongebob", "Spongebob Squarepants", "sandy", "Sandy Cheeks").rows == [[b"1", b"1"], [b"2", b"2"]]
        assert c.run("INSERT INTO address (email_address, user_id) VALUES ($1::VARCHAR, $2::INTEGER) RETURNING address.id", "sandy@example.com", "2").rows == [[b"1"]]
        refused("23503", c.run, "INSERT INTO address (email_address, user_id) VALUES ($1::VARCHAR, $2::INTEGER) RETURNING address.id", "x@example.com", "9")
        refused("0A000", c.all, 'alter table "address" add constraint "later" foreign key ("user_id") references "user_account" ("id") deferrable initially deferred')

        # Many at once: numbers stay apart, and rows never refer to what is gone.
        def work(k):
            r, x = random.Random(k), s.open()
            for _ in range(40):
                try:
                    if r.random() < .3: x.all(f"delete from nest where id = {r.randint(1, 60)}")
                    elif r.random() < .5: x.all("insert into nest (spot) values ('new')")
                    else: x.all(f"insert into kid (nest, age) values ({r.randint(1, 60)}, 1)")
                except Refused as e: assert e.code in ("23503", "40001"), e
        with ThreadPoolExecutor(8) as pool: list(pool.map(work, range(8)))
        assert c.ask("select count(*) from kid where nest not in (select id from nest)") == [("0",)] and c.ask("select count(*) - count(distinct id) from nest union all select count(*) - count(distinct id) from kid") == [("0",), ("0",)]

# ---------------------------------------------------------------- answers

EPOCH = 946684800000000

def schemas():
    """Schemas and attached databases, as clients see them, who say public for main."""
    with Server("-files") as s:
        c, d, other = s.open(), s.open(), pathlib.Path(FOLDER.name) / "other.bdb"
        for q, tag in (("create schema raw", "CREATE SCHEMA"), ("create table raw.birds (id int primary key, name text)", "CREATE TABLE"), ("create schema if not exists public", "CREATE SCHEMA"), ("create table public.birds (id int)", "CREATE TABLE"),
                       ("insert into raw.birds values (1, 'owl'), (2, 'tit')", "INSERT 0 2"), ("insert into public.birds values (7)", "INSERT 0 1"), ("set search_path to raw, public", "SET"), ("insert into birds values (3, 'rook')", "INSERT 0 1"),
                       (f"attach '{other}'", "ATTACH"), ("create table other.seen as from raw.birds", "CREATE TABLE"), ("use other", "USE"), ("reset search_path", "RESET")): got = c.all(q)[-1].tag; assert got == tag, (q, got)
        assert c.ask("select (select count(*) from raw.birds), (select count(*) from birds), (select count(*) from other.seen), (select public.birds.id from public.birds)") == [("3", "1", "3", "7")]
        for value, shown in (("raw", "raw"), ("'raw'", "raw"), ('"$user", public', "main"), ("nothere, raw", "raw"), ("public", "main"), ("other.main", "other.main")):
            c.all(f"set search_path = {value}"); assert c.ask("show search_path") == [(shown,)], value
        c.all("use main"); c.all("reset all"); c.all("set schema 'raw'"); assert c.ask("select current_schema(), current_schemas(true)") == [("raw", "{pg_catalog,raw,main}")]
        assert c.ask("select 'birds'::regclass::oid = 'raw.birds'::regclass::oid, 'birds'::regclass::oid = 'public.birds'::regclass::oid, 'public.birds'::regclass::oid::regclass, 'birds'::regclass::oid::regclass") == [("t", "f", "main.birds", "birds")]
        c.all("discard all"); assert c.ask("show search_path") == [("main",)]
        for code, q in (("3F000", "set search_path to nothere"), ("0A000", "set search_path to raw, other"), ("42P06", "create schema raw"), ("3F000", "create table nothere.t (x int)"), ("42P01", "select * from nothere.t"), ("2BP01", "drop schema raw"), ("3F000", "drop schema nothere"),
                        ("42P04", f"attach '{other}'"), ("3D000", "detach nothere"), ("3D000", "create schema nothere.x")): refused(code, c.all, q)
        c.all("set search_path to public")
        # What clients ask about tables in schemas, as psql does
        assert c.ask("select n.nspname, c.relname, pg_table_is_visible(c.oid) from pg_class c join pg_namespace n on n.oid = c.relnamespace where c.relkind = 'r' and n.nspname in ('raw', 'main') order by 1") == [("main", "birds", "t"), ("raw", "birds", "f")]
        assert ("raw",) in c.ask("select nspname from pg_namespace") and c.ask("select table_schema from information_schema.tables where table_name = 'birds' order by 1") == [("main",), ("raw",)]
        assert c.ask("select i.relname, conrelid::regclass from pg_constraint k join pg_class i on i.oid = k.conindid") == [("birds_id_pkey", "raw.birds")]
        # Prepared, and by another connection, which has to attach the file for itself.
        c.run("create schema more"); c.run("create table more.t as select $1::int x", "5"); c.run("insert into more.t values ($1)", "6"); assert [tuple(r) for r in c.run("select sum(x) from more.t where x < $1", "100").rows] == [(b"11",)]
        refused("42P01", d.all, "select * from other.seen"); d.all(f"attach '{other}' as o (read_only)"); assert d.ask("select count(*) from o.seen") == [("3",)]; refused("25006", d.all, "delete from o.seen")
        c.all("begin; delete from other.seen where id = 1"); assert d.ask("select count(*) from o.seen") == [("3",)]; refused("25001", c.all, "delete from birds"); d.all("insert into birds values (8)"); c.all("rollback")
        c.all("detach other"); d.all("detach o"); c.all("drop schema more cascade; drop schema raw cascade"); assert c.ask("show tables") == [("birds",)] or c.ask("select count(*) from birds") == [("2",)]
    with Server() as s:  # Who may not read files may not attach them either.
        c = s.open()
        refused("42501", c.all, f"attach '{other}'"); c.all("attach ':memory:' as m; create table m.t as select 1 x"); assert c.ask("select * from m.t") == [("1",)]

def pg_list(s, at, item):
    """Reads `{1,NULL,"a b"}` from `at` on."""
    out = []
    at += 1
    while s[at] != "}":
        if s[at] == ",": at += 1; continue
        if s[at] == '"':
            cell, at = "", at + 1
            while s[at] != '"':
                if s[at] == "\\": at += 1
                cell, at = cell + s[at], at + 1
            at += 1
            out.append(from_text(item, cell))
        else:
            to = min(i for i in (s.find(",", at), s.find("}", at)) if i >= 0)
            out.append(None if s[at:to] == "NULL" else from_text(item, s[at:to]))
            at = to
    return out

ITEMS = {1000: 16, 1001: 17, 1016: 20, 1009: 25, 1022: 701, 1182: 1082, 1183: 1083, 1115: 1114, 1185: 1184, 1187: 1186, 1231: 1700, 199: 114}

def number(x): return "NaN" if math.isnan(x) else x

def from_json(s): return plain(json.loads(s, parse_float=lambda x: number(float(x))))

def plain(v):
    if isinstance(v, float): return number(v)
    if isinstance(v, list): return [plain(x) for x in v]
    if isinstance(v, dict): return {k: plain(x) for k, x in v.items()}
    return v

def from_text(oid, s):
    if s is None: return None
    if oid in ITEMS: return pg_list(s, 0, ITEMS[oid])
    if oid == 16: return {"t": True, "f": False}[s]
    if oid == 20: return int(s)
    if oid == 701: return number(float(s))
    if oid == 114: return from_json(s)
    if oid == 17: return bytes.fromhex(s[2:])
    if oid == 1186:
        months = days = us = 0
        for n, unit in re.findall(r"([+-]?\d+) (year|mon|day)s?", s): months, days = months + int(n) * {"year": 12, "mon": 1, "day": 0}[unit], days + (int(n) if unit == "day" else 0)
        if m := re.search(r"([+-]?)(\d+):(\d\d):(\d\d)(?:\.(\d+))?$", s): us = (int(m[2]) * 3600 + int(m[3]) * 60 + int(m[4])) * 1000000 + int((m[5] or "").ljust(6, "0")); us = -us if m[1] == "-" else us
        return (months, days, us)
    return s

def day(n):
    """The date `n` days after 1970, in any year."""
    era, d = divmod(n + 719468, 146097)
    y = (d - d // 1460 + d // 36524 - d // 146096) // 365
    r = d - (365 * y + y // 4 - y // 100)
    m = (5 * r + 2) // 153
    year = y + era * 400 + (m >= 10)
    return f"{year if year > 0 else 1 - year:04}-{m + 3 if m < 10 else m - 9:02}-{r - (153 * m + 2) // 5 + 1:02}", " BC" if year <= 0 else ""

def clock(us): return f"{us // 3600000000:02}:{us // 60000000 % 60:02}:{us // 1000000 % 60:02}" + (f".{us % 1000000:06}".rstrip("0") if us % 1000000 else "")

def from_binary(oid, b):
    if b is None: return None
    if oid in ITEMS:
        dims, _, item = struct.unpack(">iiI", b[:12])
        assert item == ITEMS[oid] and dims in (0, 1)
        out, at = [], 20
        for _ in range(struct.unpack(">i", b[12:16])[0] if dims else 0):
            n = struct.unpack(">i", b[at:at + 4])[0]
            out.append(None if n < 0 else from_binary(item, b[at + 4:at + 4 + n]))
            at += 4 + max(n, 0)
        return out
    if oid == 16: return {b"\1": True, b"\0": False}[b]
    if oid == 20: return struct.unpack(">q", b)[0]
    if oid == 701: return number(struct.unpack(">d", b)[0])
    if oid == 114: return from_json(b)
    if oid == 17: return b
    if oid == 1186: us, days, months = struct.unpack(">qii", b); return (months, days, us)
    if oid == 1082: return "".join(day(struct.unpack(">i", b)[0] + 10957))
    if oid == 1083: return clock(struct.unpack(">q", b)[0])
    if oid in (1114, 1184):
        d, us = divmod(struct.unpack(">q", b)[0] + EPOCH, 86400000000)
        date, era = day(d)
        return f"{date} {clock(us)}{'+00' if oid == 1184 else ''}{era}"
    if oid == 1700:
        n, weight, sign, scale = struct.unpack(">hhHh", b[:8])
        digits = struct.unpack(f">{n}h", b[8:])
        whole = sum(d * 10000 ** (n - 1 - i) for i, d in enumerate(digits))
        shift = 4 * (weight + 1 - n) + scale
        whole = whole * 10 ** shift if shift >= 0 else whole // 10 ** -shift
        s = str(whole).rjust(scale + 1, "0")
        return ("-" if sign == 0x4000 else "") + (s[:-scale] + "." + s[-scale:] if scale else s)
    return b.decode()

def alike(a, b):
    """The same but for the last digits of numbers, which depend on the order in which threads add them up."""
    if isinstance(a, list) and isinstance(b, list): return len(a) == len(b) and all(map(alike, a, b))
    if isinstance(a, dict) and isinstance(b, dict): return a.keys() == b.keys() and all(alike(a[k], b[k]) for k in a)
    if a == b: return type(a) == type(b) or not isinstance(a, bool) and not isinstance(b, bool)
    return isinstance(a, float) and isinstance(b, float) and math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-9)

def same_rows(a, b): return alike(a, b) or alike(*(sorted(x, key=lambda r: [f"{v:.6g}" if isinstance(v, float) else repr(v) for v in r]) for x in (a, b)))

def loose(v):
    """What is in a struct is JSON for the client, with DECIMAL as a number. The shell has it as text."""
    if isinstance(v, list): return [loose(x) for x in v]
    if isinstance(v, dict): return {k: loose(x) for k, x in v.items()}
    if isinstance(v, str) and re.fullmatch(r"-?\d*\.?\d+", v): return float(v)
    return float(v) if isinstance(v, int) and not isinstance(v, bool) else v

def as_shell(oid, v):
    """A value as the shell has it in JSON. None of them for what looks different there."""
    if oid == 1082 and v and v.endswith(" BC"): return v.replace(" BC", " (BC)")
    if oid in (1114, 1184) and v and v.endswith(" BC"): return None
    return v

def answers(part=0, of=1):
    jobs, servers, total = [], [], [0, 0, 0]
    folder = pathlib.Path(FOLDER.name)
    for f in sorted((ROOT / "tests/sql").glob("*.sql"))[part::of]:
        setup, *queries = f.read_text().split("-- check\n")
        db = folder / f"{f.stem}.bdb"
        subprocess.run([DUCK, db, "-csv", "-c", setup.strip() or "checkpoint"], stdout=subprocess.DEVNULL, check=True, cwd=ROOT, env={**os.environ, "TZ": "UTC"})
        qs = [x for part in queries for x in re.split(r";[^;\n]*(?:\n|$)", part.strip() + "\n") if x.strip()]
        # Those that change something or set something up would be in the way of the others.
        # The shell opens the file for reading only, which duckdb_databases() says.
        # And `[1,]` is taken for JSON, but Python cannot read it.
        qs = [q for q in qs if "'[1,]'" not in q and "duckdb_databases" not in q and "nextval" not in q and not re.search(r"(^|;)\s*(create|insert|update|delete|merge|with\b[^;]*\)\s*(?:insert|update|delete|merge)\b|truncate|alter|drop|begin|start|commit|end|abort|rollback|copy|set|use|attach|detach|pragma|reset|checkpoint|vacuum|\.)", q, re.I | re.M)]
        jobs.append((f.stem, db, qs))
    def one(job):
        name, db, qs = job
        bad, seen = [], 0
        with Server("-files", path=str(db)) as s:
            c = s.open()
            for q in qs:
                p = subprocess.run([DUCK, "-readonly", db, "-json", "-c", q], capture_output=True, text=True, cwd=ROOT, env={**os.environ, "TZ": "UTC"})
                try: r = c.all(q)
                except Refused as e:
                    if p.returncode == 0 or e.text.split(" (byte")[0][:60] not in p.stderr: bad.append(f"{q}\n   server: {e}\n   shell:  {p.stderr or p.stdout[:200]}")
                    continue
                if p.returncode: bad.append(f"{q}\n   only the shell fails: {p.stderr}"); continue
                # The shell prints one array for each statement.
                want, at, d = [], 0, json.JSONDecoder(object_pairs_hook=lambda x: ("row", x), parse_float=lambda x: number(float(x)))
                text = p.stdout.strip()
                try:
                    while at < len(text): v, at = d.raw_decode(text, at); want.append(v); at += len(text[at:]) - len(text[at:].lstrip())
                except ValueError as e: bad.append(f"{q}\n   the shell writes JSON that cannot be read: {e}: {text[:300]}"); continue
                shown = [x for x in r if x.columns]
                if len(r) == 1:
                    try: b = c.run(q, binary=True)
                    except Refused as e: bad.append(f"{q}\n   in binary: {e}"); continue
                    x, y = ([[f(o, v) for o, v in zip(z.oids, row)] for row in t] for f, z, t in ((from_text, r[0], [[None if v is None else v.decode() for v in row] for row in r[0].rows]), (from_binary, b, b.rows)))
                    if b.oids != r[0].oids or b.names != r[0].names or not same_rows(x, y): bad.append(f"{q}\n   text:   {str(x)[:300]}\n   binary: {str(y)[:300]}")
                for x, w in zip(shown, want):
                    mine = [[as_shell(o, from_text(o, None if v is None else v.decode())) for o, v in zip(x.oids, row)] for row in x.rows]
                    theirs = [[plain(untuple(v)) for _, v in row[1]] for row in w]
                    skip = [i for i, o in enumerate(x.oids) if o in (17, 1186, 1001, 1187)]
                    if any(row for row in mine) and any(v is None and o in (1114, 1184) for row in mine for o, v in zip(x.oids, row)): skip += [i for i, o in enumerate(x.oids) if o in (1114, 1184)]
                    for t in (mine, theirs):
                        for row in t:
                            for i in skip: row[i] = None
                            for i, o in enumerate(x.oids):
                                if o in (114, 199): row[i] = loose(row[i])
                                if o == 1700 and row[i]: row[i] = row[i].replace("-.", "-0.") if row[i][0] == "-" else re.sub(r"^\.", "0.", row[i])
                    if not same_rows(mine, theirs): bad.append(f"{q}\n   server: {str(mine)[:400]}\n   shell:  {str(theirs)[:400]}")
                    seen += 1
        return name, len(qs), seen, bad
    failed = 0
    with ThreadPoolExecutor(4) as pool:
        for name, n, seen, bad in pool.map(one, jobs):
            total[0] += n; total[1] += seen; failed += len(bad)
            for b in bad[:5]: print(f"FAIL {name}: {b}")
    print(f"{total[0]} queries, {total[1]} results compared, {failed} differ")
    assert not failed and total[1] > 1000 // of

def untuple(v):
    if isinstance(v, tuple): return {k: untuple(x) for k, x in v[1]}
    if isinstance(v, list): return [untuple(x) for x in v]
    return v

# ---------------------------------------------------------------- crowd

def crowd(seconds):
    with Server("-connections", "100", quiet=True) as s:
        a = s.open()
        a.all("create table accounts as select range as id, 1000 as money from range(50); create unique index by_id on accounts(id); create table moves(who int, n int, unique(who, n))")
        others = [s.open() for _ in range(99)]
        # The next one is told why it cannot come in, and can when somebody has left.
        refused("53300", s.open)
        others.pop().close()
        for _ in range(100):
            try: others.append(s.open()); break
            except Refused: time.sleep(.02)
        assert len(others) == 99
        for c in others: assert c.ask("select count(*) from accounts") == [("50",)]
        rss = [int(subprocess.run(["ps", "-o", "rss=", "-p", c.ask("select pg_backend_pid()")[0][0]], capture_output=True, text=True).stdout) for c in others[:5]]
        end, done, killed = time.time() + seconds, [0] * 99, [0]
        def work(i):
            r, c = random.Random(i), others[i]
            c.all("set lock_timeout = '60s'")
            while time.time() < end:
                x, y, m = r.randrange(50), r.randrange(50), r.randrange(1, 9)
                try:
                    if i % 3:
                        assert c.ask("select sum(money), count(*) from accounts") == [("50000", "50")]
                        done[i] += 1
                        continue
                    c.all("begin")
                    c.run("update accounts set money = money - $2 where id = $1", x, m); c.run("update accounts set money = money + $2 where id = $1", y, m); c.run("insert into moves values ($1, $2)", i, done[i])
                    c.all("commit")
                    done[i] += 1
                except Refused as e:
                    assert e.code == "40001", e
                    c.all("rollback")
        def kill():
            """Now and then a connection dies in the middle of what it does."""
            r = random.Random(1)
            while time.time() < end:
                try: c = s.open()
                except Refused: time.sleep(.05); continue
                pid = int(c.ask("select pg_backend_pid()")[0][0])
                c.all("set lock_timeout = '60s'")
                c.send(b"Q", b"begin; update accounts set money = money + 1; update accounts set id = id + 1; insert into moves select -1, range from range(200000)\0" if r.random() < .5 else SLOW.encode() + b"\0")
                time.sleep(r.random() * .3)
                # Killed or left by its client. It never says COMMIT, so nothing of it may be there.
                if r.random() < .7: os.kill(pid, 9); killed[0] += 1
                c.s.close()
                time.sleep(.05)
        others.pop().close()
        time.sleep(.2)
        with ThreadPoolExecutor(100) as pool:
            killer = pool.submit(kill)
            jobs = [pool.submit(work, i) for i in range(98)]
            for j in jobs: j.result()
            killer.result()
        moves = sum(done[i] for i in range(98) if i % 3 == 0)
        assert a.ask("select count(*) from moves") == [(str(moves),)] and a.ask("select sum(money) from accounts") == [("50000",)]
        assert a.ask("select sum(mistakes), count(*) from check_indexes()") == [("0", "2")]
        refused("23505", a.all, f"insert into moves select who, n from moves limit 1")
        # Some die in the middle of a transaction. What they had not committed is gone, and nobody else notices.
        end = time.time() + 2
        n = 0
        for c in others[60:70]:
            pid = int(c.ask("select pg_backend_pid()")[0][0])
            c.all("begin; update accounts set money = 0; insert into moves select -1, range from range(100000)" if n % 2 == 0 else "begin; select 1")
            os.kill(pid, 9)
            closed(c.ask, "select 1")
            n += 1
            assert a.ask("select sum(money), (select count(*) from moves) from accounts") == [("50000", str(moves))]
            a.all("insert into moves select -2, count(*) from moves"); moves += 1
        time.sleep(.1)
        # The end of the server is the end of what runs, and it does not take long.
        for c in others[:4]: c.send(b"Q", SLOW.encode() + b"\0")
        others[5].all("begin; insert into moves values (7, 7)")
        time.sleep(.3)
        took = s.end()
        assert took < 3, took
        for c in others[:6]: closed(c.results)
        assert sum("signal 9" in x for x in s.said) == 10 + killed[0] > 12, (s.said, killed)
        out = subprocess.run([DUCK, "-readonly", s.path, "-csv", "-c", "select count(*) from moves"], capture_output=True, text=True).stdout.split()[1]
        assert int(out) == moves, (out, moves)
        s.p = subprocess.Popen(["sleep", "60"]); s.p.kill(); s.p.wait()
        s.end = lambda: 0
    # Ctrl-C ends it too. If it is killed, the connections notice.
    s = Server(); c = s.open(); c.ask("select 1"); s.end(signal.SIGINT); closed(c.ask, "select 1")
    s = Server(); c = s.open(); c.send(b"Q", SLOW.encode() + b"\0"); time.sleep(.2); s.p.kill(); s.p.wait(); t = time.time(); closed(c.results); assert time.time() - t < 3
    print(f"100 connections, {sum(done)} transactions and queries in {seconds} s, {killed[0] + 10} killed, {max(rss) // 1024} MB each, ended in {took:.2f} s")

# ---------------------------------------------------------------- odd

def odd(n, seed):
    """Messages that are cut, longer than they say, or full of noise. A connection may be closed for it, but the process must not
    crash, and one connection must not get in the way of others."""
    r = random.Random(seed)
    def text(k): return bytes(r.choice(b"select1 from t$'\"\\;(),{}[]\0\xff\n") for _ in range(k))
    def message():
        whole = lambda k, b: k + struct.pack(">I", len(b) + 4) + b
        some = [
            lambda: whole(b"Q", r.choice([b"select 1", b"begin", b"commit", b"select * from t", b"copy t from stdin", b"copy t from stdin (format binary)", b"copy t to stdout", b"insert into t values (1)", b"fetch 5 from k", b"declare k cursor for select 1", b"select $1"]) + b"\0"),
            lambda: whole(b"P", r.choice([b"\0", b"n\0"]) + r.choice([b"select $1", b"select $2::int + $1", b"insert into t values ($1)", b""]) + b"\0" + struct.pack(">H", 1) + struct.pack(">I", r.choice([0, 20, 25, 1700, 1016, 1184, 114, 9999, 4294967295]))),
            lambda: whole(b"B", b"\0" + r.choice([b"\0", b"n\0"]) + struct.pack(">HHHi", 1, r.randrange(3), r.randrange(3), r.choice([-1, 0, 4, 8, 1 << 30, -5])) + text(r.choice([0, 4, 8, 20])) + struct.pack(">HH", 1, r.randrange(2))),
            lambda: whole(b"D", r.choice([b"P\0", b"S\0", b"Sn\0", b"", b"X"])),
            lambda: whole(b"E", b"\0" + struct.pack(">I", r.choice([0, 1, 4294967295]))),
            lambda: whole(b"C", r.choice([b"S\0", b"P\0", b"Sn\0", b"", b"S"])),
            lambda: whole(b"S", b""), lambda: whole(b"H", b""), lambda: whole(b"c", b""), lambda: whole(b"f", b"why\0"),
            lambda: whole(b"d", r.choice([b"1\n2\n", b"PGCOPY\n\xff\r\n\0" + bytes(8) + b"\xff\xff", text(30)])),
            lambda: whole(bytes([r.randrange(256)]), text(r.randrange(20))),
        ]
        return r.choice(some)()
    with Server() as s:
        good = s.open()
        good.all("create table t(a int)")
        for k in range(n):
            c = s.open(login=r.random() < .9)
            data = b"".join(message() for _ in range(r.randrange(1, 12)))
            how = r.random()
            if how < .3: data = bytearray(data); [data.__setitem__(r.randrange(len(data)), r.randrange(256)) for _ in range(r.randrange(1, 4))]; data = bytes(data)
            elif how < .4: data = data[:r.randrange(len(data))]
            elif how < .45: data = os.urandom(100)
            elif how < .5: data += b"Q\x7f\xff\xff\xff"
            try:
                c.s.sendall(data + (b"X\0\0\0\4" if r.random() < .5 else b""))
                c.s.shutdown(1)
                c.s.settimeout(20)
                while c.s.recv(65536): pass
            except TimeoutError: raise AssertionError(f"round {k}: the server waits for more, though the client has nothing to say: {data}")
            except OSError: pass
            c.s.close()
            if k % 20 == 0: assert good.ask("select 'fine'") == [("fine",)]
        good.all("delete from t; insert into t values (1)")
        assert good.ask("select * from t") == [("1",)]
    print(f"{n} clients with mistakes, seed {seed}")

what, *rest = sys.argv[1:] or ["talk"]
if what == "talk":
    parts = [greetings, passwords, statements, settings, values, extended, copies, stopping, fences]
    parts = [p for p in parts if not rest or p.__name__ in rest]
    def timed(p): t = time.time(); p(); return f"{p.__name__} {time.time() - t:.1f} s"
    with ThreadPoolExecutor(3) as pool: print(", ".join(pool.map(timed, parts)))
elif what == "tools": tools(); rules(); schemas(); print("psql, SQLAlchemy and others get what they ask for")
elif what == "answers": answers(*(int(x) for x in rest))
elif what == "crowd": crowd(int(rest[0]) if rest else 8)
elif what == "odd": odd(int(rest[0]), int(rest[1]))
