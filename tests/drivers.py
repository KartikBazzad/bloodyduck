#!/usr/bin/env python3
"""Uses `bloodyduck serve` with programs that others have made: psql, psycopg, asyncpg and SQLAlchemy.

drivers.py [must]   Leaves out what is not installed, unless it is called with `must`. Then only psql may be missing.
"""
import asyncio, concurrent.futures, datetime as dt, decimal, os, pathlib, random, shutil, signal, subprocess, sys, tempfile, time
ROOT = pathlib.Path(__file__).resolve().parent.parent
DUCK = os.environ.get("BLOODYDUCK") or str(ROOT / "bin/bloodyduck")
SECRET = "quack quack"
SLOW = "select sum(a.range * b.range % 7) from range(1000000) a, range(100000) b"
WHEN = dt.datetime(2024, 1, 2, 3, 4, 5, 678900, tzinfo=dt.timezone.utc)
VALUES = [(1, "wren", decimal.Decimal("9.50"), dt.date(2024, 2, 29), WHEN, [1, None, 3], True, 0.1, b"\0\xff", {"a": [1, 2]}, dt.time(10, 11, 12), dt.timedelta(days=2, hours=3)),
          (2, "it's \"odd\"\n\\ ü", decimal.Decimal("-0.05"), dt.date(1, 1, 1), WHEN - dt.timedelta(days=40000), [], False, 1e300, b"", {}, dt.time(0), dt.timedelta(0)), (3, *[None] * 11)]
TABLE = "create table birds(id int not null, name varchar, weight decimal(10,2) default 1.5, day date, seen timestamptz, tags int[], ringed boolean, x double, raw blob, j json, t time, i interval)"

def with_psql(port):
    env = {**os.environ, "PGHOST": "127.0.0.1", "PGPORT": str(port), "PGUSER": "me", "PGDATABASE": "birds", "PGPASSWORD": SECRET, "PSQLRC": "/dev/null", "PAGER": "cat"}
    bad = []  # all that goes wrong, as this mostly runs on GitHub
    def psql(*commands, ok=True, given=None):
        p = subprocess.run(["psql", "-X", "-v", "ON_ERROR_STOP=1", *(x for c in commands for x in ("-c", c))], env=env, capture_output=True, text=True, timeout=60, input=given)
        if (p.returncode == 0) != ok: bad.append(f"{commands or given}: {p.stdout}\n{p.stderr}")
        return p.stdout if ok else p.stderr
    def check(fine, what):
        if not fine: bad.append(str(what))
    psql("create table p(a int not null, b varchar default 'x', c decimal(5,2)); create view pv as select a from p", "insert into p values (1, 'one', 1.5), (2, null, 2)")
    out = psql("select * from p order by a")
    check("one" in out and "1.50" in out and "(2 rows)" in out, out)
    out = psql("insert into p(a) values (3), (4)")
    check("INSERT 0 2" in out, out)
    for c, words in (("\\d", ["p", "pv", "view", "table"]), ("\\dt", ["p"]), ("\\d p", ["bigint", "numeric(5,2)", "not null", "'x'"]), ("\\d+ p", ["bigint", "plain"]), ("\\d+ pv", ["select a from p"]), ("\\l", ["UTF8"]), ("\\dn", ["main"]), ("\\du", ["me"]), ("\\dv", ["pv"]), ("\\di", []), ("\\df", []), ("\\conninfo", ["birds"]), ("\\dt+", ["p"]), ("\\sv pv", None)):
        if words is None: continue
        out = psql(c)
        check(all(w in out for w in words), f"{c}: {out}")
    with tempfile.TemporaryDirectory() as tmp:
        f = f"{tmp}/p.csv"
        psql(f"\\copy (select a, b from p order by a) to '{f}' csv header")
        got = open(f).read() if os.path.exists(f) else "no file"
        check(got == "a,b\n1,one\n2,\n3,x\n4,x\n", got)
        out = psql(f"\\copy p(a, b) from '{f}' csv header")
        check("COPY 4" in out, out)
    for q, word in (("select * from nope", "does not exist"), ("select 1 +* 2", "^")): out = psql(q, ok=False); check(word in out, f"{q}: {out}")
    out = psql(given="select count(*)\nfrom p;\n\\set n 2\nselect * from p where a = :n \\gx\n")
    check("8" in out, out)
    # Ctrl-C
    p = subprocess.Popen(["psql", "-X", "-c", SLOW], env=env, stderr=subprocess.PIPE, text=True)
    time.sleep(1); p.send_signal(signal.SIGINT)
    out = p.communicate(timeout=20)[1]
    check("Interrupted" in out, out)
    assert not bad, f"psql: {len(bad)} problems\n" + "\n".join(bad)
    return subprocess.run(["psql", "--version"], capture_output=True, text=True).stdout.strip()

def with_psycopg(port):
    import psycopg
    from psycopg.types.json import Json
    how = f"host=127.0.0.1 port={port} user=me dbname=birds password='{SECRET}'"
    with psycopg.connect(how) as con:
        con.execute(TABLE)
        insert = f"insert into birds values ({', '.join(['%s'] * 12)})"
        rows = [tuple(Json(v) if isinstance(v, dict) else v for v in r) for r in VALUES]
        con.execute(insert, rows[0])
        con.cursor().executemany(insert, rows[1:])
        for binary in (False, True):
            with con.cursor(binary=binary) as cur:
                got = cur.execute("select * from birds order by id").fetchall()
                assert got == VALUES, f"binary={binary}\n{got}\n{VALUES}"
                assert cur.execute("select * from birds where id = %s and name = %s and seen <= %s", (1, "wren", WHEN)).fetchone() == VALUES[0]
                assert cur.execute("select id from birds where id = any(%s) order by id", ([1, 3],)).fetchall() == [(1,), (3,)]
        assert con.info.transaction_status == psycopg.pq.TransactionStatus.INTRANS
        try: con.execute("select 1 from nothing")
        except psycopg.errors.UndefinedTable: con.rollback()
        else: raise AssertionError
    with psycopg.connect(how, autocommit=True) as con:
        con.execute(TABLE)
        con.execute(f"insert into birds values ({', '.join(['%s'] * 12)})", rows[0])
        with con.transaction(): con.execute("update birds set name = 'robin'")
        with con.transaction():
            con.execute("update birds set name = 'swan'")
            try:
                with con.transaction(): con.execute("delete from birds"); con.execute("select 1 from nothing")
            except psycopg.errors.UndefinedTable: pass
            with con.transaction(): con.execute("update birds set name = 'robin' where name = 'swan'")
        con.execute("create table keyed(id int primary key, name text not null)")
        with con.cursor() as cur: cur.executemany("insert into keyed values (%s, %s) on conflict (id) do update set name = excluded.name", [(1, "a"), (2, "b"), (1, "c")])
        assert con.execute("select * from keyed order by id").fetchall() == [(1, "c"), (2, "b")]
        for v, kind in (((1, "x"), psycopg.errors.UniqueViolation), ((3, None), psycopg.errors.NotNullViolation)):
            try: con.execute("insert into keyed values (%s, %s)", v)
            except kind: pass
            else: raise AssertionError(v)
        con.execute("drop table keyed")
        # The same statement many times is prepared after a while.
        for i in range(20): assert con.execute("select name, %s::int from birds where id = %s", (i, 1)).fetchone() == ("robin", i)
        con.execute("create table many(a int, b varchar)")
        with con.cursor().copy("copy many from stdin") as copy:
            for i in range(10000): copy.write_row((i, f"row {i}" if i % 7 else None))
        with con.cursor().copy("copy (select * from many order by a) to stdout") as copy: assert sum(1 for _ in copy.rows()) == 10000
        with con.transaction(), con.cursor(name="slowly") as cur:
            cur.itersize = 100
            assert sum(r[0] for r in cur.execute("select a from many")) == 49995000
        with con.pipeline(): cs = [con.execute("select %s::int", (i,)) for i in range(200)]
        assert [c.fetchone()[0] for c in cs] == list(range(200))
        with concurrent.futures.ThreadPoolExecutor(1) as pool:
            job = pool.submit(con.execute, SLOW)
            time.sleep(.5); con.cancel_safe()
            try: job.result(20)
            except psycopg.errors.QueryCanceled: pass
            else: raise AssertionError
        assert con.execute("select version()").fetchone()[0].startswith("PostgreSQL")
        con.execute("drop table birds; drop table many")
    try: psycopg.connect(how.replace(SECRET, "wrong"))
    except psycopg.OperationalError as e: assert "password" in str(e), e
    else: raise AssertionError
    # A hundred at a time, each with changes and queries.
    with psycopg.connect(how, autocommit=True) as con: con.execute("create table sums(who int, n int)")
    def one(i):
        with psycopg.connect(how, autocommit=True) as con:
            con.execute("set lock_timeout = '60s'")
            time.sleep(.5)
            for k in range(5):
                con.execute("insert into sums values (%s, %s)", (i, k))
                assert con.execute("select sum(n), count(*) from sums where who = %s", (i,)).fetchone() == (k * (k + 1) // 2, k + 1)
    with concurrent.futures.ThreadPoolExecutor(100) as pool: list(pool.map(one, range(100)))
    with psycopg.connect(how, autocommit=True) as con: assert con.execute("select count(*) from sums").fetchone() == (500,)
    return f"psycopg {psycopg.__version__}"

def with_asyncpg(port):
    import asyncpg, json
    async def work():
        con = await asyncpg.connect(host="127.0.0.1", port=port, user="me", database="birds", password=SECRET)
        await con.execute(TABLE)
        insert = f"insert into birds values ({', '.join(f'${i + 1}' for i in range(12))})"
        rows = [tuple(json.dumps(v) if isinstance(v, dict) else v for v in r) for r in VALUES]
        await con.executemany(insert, rows)
        got = [tuple(json.loads(v) if k == "j" and v is not None else v for k, v in r.items()) for r in await con.fetch("select * from birds order by id")]
        assert got == VALUES, f"{got}\n{VALUES}"
        async with con.transaction():
            await con.execute("delete from birds where id = $1", 2)
            assert [r["id"] async for r in con.cursor("select id from birds order by id")] == [1, 3]
            try:
                async with con.transaction(): await con.execute("delete from birds"); await con.fetch("select 1 from nothing")
            except asyncpg.UndefinedTableError: pass
        try: await con.fetch(SLOW, timeout=.5)
        except (asyncio.TimeoutError, asyncpg.QueryCanceledError): pass
        else: raise AssertionError
        assert await con.fetchval("select count(*) from birds") == 2
        await con.copy_records_to_table("birds", records=[(i, f"b{i}") for i in range(10, 2000)], columns=["id", "name"])
        assert await con.fetchval("select count(*) from birds") == 1992
        await con.execute("drop table birds")
        await con.close()
        async with asyncpg.create_pool(host="127.0.0.1", port=port, user="me", database="birds", password=SECRET, min_size=5, max_size=20) as pool:
            assert sorted(await asyncio.gather(*(pool.fetchval("select $1::int * 2", i) for i in range(500)))) == [2 * i for i in range(500)]
    asyncio.run(work())
    return f"asyncpg {asyncpg.__version__}"

def with_sqlalchemy(port):
    import sqlalchemy as sa
    e = sa.create_engine(sa.URL.create("postgresql+psycopg", "me", SECRET, "127.0.0.1", port, "birds"))
    m = sa.MetaData()
    t = sa.Table("ducks", m, sa.Column("id", sa.BigInteger, nullable=False), sa.Column("name", sa.Text), sa.Column("weight", sa.Numeric(6, 2), server_default="1.5"), sa.Column("seen", sa.DateTime(timezone=True)))
    m.create_all(e); m.create_all(e)
    with e.begin() as con:
        con.execute(t.insert(), [{"id": 1, "name": "coot", "seen": WHEN}, {"id": 2, "name": None, "seen": None}])
        assert con.execute(sa.select(t).order_by(t.c.id)).all() == [(1, "coot", decimal.Decimal("1.50"), WHEN), (2, None, decimal.Decimal("1.50"), None)]
        assert con.execute(sa.select(sa.func.count()).select_from(t).where(t.c.name.in_(["coot", "swan"]))).scalar() == 1
        with con.begin_nested() as inner: con.execute(t.delete()); inner.rollback()
        with con.begin_nested(): con.execute(t.update().where(t.c.id == 2).values(name="swan"))
        assert con.execute(sa.select(t.c.name).order_by(t.c.id)).scalars().all() == ["coot", "swan"]
    look = sa.inspect(e)
    assert "ducks" in look.get_table_names() and look.has_table("ducks") and not look.has_table("geese")
    assert [(c["name"], str(c["type"]), c["nullable"]) for c in look.get_columns("ducks")] == [("id", "BIGINT", False), ("name", "TEXT", True), ("weight", "NUMERIC(6, 2)", True), ("seen", "TIMESTAMP", True)], look.get_columns("ducks")
    assert look.get_pk_constraint("ducks")["constrained_columns"] == [] and look.get_indexes("ducks") == [] and look.get_foreign_keys("ducks") == []
    back = sa.Table("ducks", sa.MetaData(), autoload_with=e)
    assert list(back.c.keys()) == ["id", "name", "weight", "seen"]
    # Keys and indexes
    from sqlalchemy.dialects.postgresql import insert
    from sqlalchemy.orm import Session, declarative_base
    n = sa.MetaData()
    k = sa.Table("nests", n, sa.Column("tree", sa.BigInteger, primary_key=True, autoincrement=False), sa.Column("place", sa.Text, primary_key=True), sa.Column("eggs", sa.Integer, index=True), sa.Column("code", sa.Text), sa.UniqueConstraint("code", name="one_code"))
    n.create_all(e); n.create_all(e)
    look = sa.inspect(e)
    assert look.get_pk_constraint("nests")["constrained_columns"] == ["tree", "place"], look.get_pk_constraint("nests")
    assert [(u["name"], u["column_names"]) for u in look.get_unique_constraints("nests")] == [("one_code", ["code"])], look.get_unique_constraints("nests")
    assert sorted((i["name"], i["column_names"], bool(i["unique"])) for i in look.get_indexes("nests")) == [("ix_nests_eggs", ["eggs"], False), ("one_code", ["code"], True)], look.get_indexes("nests")
    assert [c.name for c in sa.Table("nests", sa.MetaData(), autoload_with=e).primary_key] == ["tree", "place"]
    with e.begin() as con:
        put = insert(k)
        put = put.on_conflict_do_update(index_elements=[k.c.tree, k.c.place], set_={"eggs": put.excluded.eggs})
        con.execute(put, [{"tree": 1, "place": "top", "eggs": 3, "code": "a"}, {"tree": 1, "place": "low", "eggs": 4, "code": "b"}])
        con.execute(put, [{"tree": 1, "place": "top", "eggs": 5, "code": "z"}])
        assert con.execute(sa.select(k.c.eggs).order_by(k.c.place)).scalars().all() == [4, 5]
    try:
        with e.begin() as con: con.execute(k.insert(), {"tree": 2, "place": "top", "code": "a"})
    except sa.exc.IntegrityError: pass
    else: raise AssertionError
    Base = declarative_base()
    class Bird(Base):
        __tablename__ = "ringed"
        ring = sa.Column(sa.Text, primary_key=True)
        weight = sa.Column(sa.Integer)
    Base.metadata.create_all(e)
    with Session(e) as s:
        s.add_all([Bird(ring="A1", weight=5), Bird(ring="A2", weight=6)]); s.commit()
        s.get(Bird, "A1").weight = 7; s.delete(s.get(Bird, "A2")); s.commit()
        s.merge(Bird(ring="A1", weight=8)); s.merge(Bird(ring="A3", weight=9)); s.commit()
        assert [(b.ring, b.weight) for b in s.query(Bird).order_by(Bird.ring)] == [("A1", 8), ("A3", 9)]
    Base.metadata.drop_all(e); n.drop_all(e); m.drop_all(e)
    return f"SQLAlchemy {sa.__version__}"

must, done, missing = sys.argv[1:] == ["must"], [], []
with tempfile.TemporaryDirectory() as folder:
    server = subprocess.Popen([DUCK, "serve", "-port", "0", "-connections", "120", f"{folder}/birds.bdb"], stderr=subprocess.PIPE, text=True, env={**os.environ, "TZ": "UTC", "BLOODYDUCK_PASSWORD": SECRET})
    port = int(server.stderr.readline().rsplit(":", 1)[1])
    try:
        for f, needs in ((with_psql, None), (with_psycopg, "psycopg"), (with_asyncpg, "asyncpg"), (with_sqlalchemy, "sqlalchemy")):
            if needs is None and not shutil.which("psql"): missing.append("psql"); continue
            if needs:
                try: __import__(needs)
                except ImportError:
                    if must: raise
                    missing.append(needs); continue
            done.append(f(port))
    finally:
        server.terminate(); server.wait(20)
        said = server.stderr.read()
        if said: print("The server said:", said)
    assert not said
print(", ".join(done) or "nothing", "work" + (f"; not installed: {', '.join(missing)}" if missing else ""))
