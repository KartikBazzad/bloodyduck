#!/usr/bin/env python3
"""CHECK, foreign keys, sequences, SERIAL and IDENTITY, as far as DuckDB has nothing to compare with.

rules.py [PART ...]                   fixed answers, several programs at once, files, and random changes (all if none is named)
rules.py random [SCRIPTS] [SEED]      random changes to tables that refer to each other, next to a model of them in Python"""
import collections, os, pathlib, random, signal, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
ARGS, sys.argv = sys.argv[1:], sys.argv[:1]
from transactions import DUCK, FAILED, Ours

def says(s, q, want):
    """`want` is a list of rows, or a text that the error has to have in it."""
    got = s.run(q)
    if isinstance(want, str): assert got == FAILED and want in s.said, f"{q}\n  gave {s.said.strip()[:600]}\n  not  {want}"
    else: assert got == sorted(want), f"{q}\n  gave {s.said.strip()[:600] if got == FAILED else got}\n  not  {sorted(want)}"

def follow(script, path=None):
    """Lines of statements. After `=>` comes what the last one has to give, rows with | between them, and after `!!` its error."""
    with tempfile.TemporaryDirectory() as d:
        s = Ours(path or d + "/t.bdb")
        for line in script.strip().splitlines():
            line = line.strip()
            if not line or line.startswith("--"): continue
            if line == "AGAIN": s.leave(); s = Ours(path or d + "/t.bdb"); continue
            q, want = (line.split(" => ", 1) + [None])[:2] if " => " in line else (line.split(" !! ", 1) + [None])[:2]
            *before, last = [x.strip() for x in q.rstrip(";").split(";")]
            for x in before: says(s, x, [])
            says(s, last, want if " !! " in line else [x.strip() for x in want.split("|")] if want is not None else [])
        s.leave()

# ---------------------------------------------------------------- fixed answers

def checks():
    follow("""
    create table t (a int check (a > 0), b int, constraint few check (a < 100 or b is null))
    insert into t values (1, 2), (200, null)
    insert into t values (0, 1) !! CHECK constraint failed on table "t" with expression CHECK((a > 0))
    insert into t values (100, 1) !! CHECK(((a < 100) OR (b IS NULL)))
    select * from t => 1,2 | 200,
    -- Names can change, and the check goes with them.
    alter table t rename column a to "my a"; alter table t rename to "T 2"
    insert into "T 2" values (0, 1) !! CHECK(("my a" > 0))
    insert into "T 2" ("my a", b) values (5, 5)
    AGAIN
    insert into "T 2" values (-4, 1) !! CHECK(("my a" > 0))
    alter table "T 2" rename to t; alter table t rename column "my a" to a
    -- Adding looks at the rows that are there.
    alter table t add check (b > 2) !! CHECK((b > 2))
    alter table t add constraint b_is_big check (b >= 2)
    alter table t add constraint b_is_big check (b >= 3) !! already has a constraint "b_is_big"
    insert into t values (1, 1) !! CHECK((b >= 2))
    alter table t drop constraint b_is_big; insert into t values (1, 1)
    alter table t drop constraint b_is_big !! has no constraint "b_is_big"
    alter table t drop constraint if exists b_is_big
    alter table t add column c int default 7 check (c > 5)
    alter table t add column d int default 1 check (d > 5) !! CHECK((d > 5))
    update t set c = 5 !! CHECK((c > 5))
    alter table t alter c type varchar !! cannot combine VARCHAR with BIGINT
    -- A column goes if only its own checks need it.
    alter table t drop column b !! depends on it
    alter table t drop constraint few; alter table t drop column b; alter table t drop column a
    select * from t => 7 | 7 | 7 | 7
    select constraint_name from duckdb_constraints() => t_c_check
    -- With functions of one's own
    create function is_odd(x) as x % 2 = 1; create table o (x int check (is_odd(x)))
    insert into o values (1), (3); insert into o values (4) !! CHECK
    drop function is_odd !! Dependency Error
    drop table o; drop function is_odd
    -- Several of one name get numbers.
    create table n (x int, check (x > 0), check (x > 1), check (x > 2))
    select constraint_name from duckdb_constraints() where table_name = 'n' => n_x_check | n_x_check1 | n_x_check2
    -- What fails changes nothing, in a transaction or not.
    create table big (x int check (x < 250000))
    insert into big select range from range(300000) !! CHECK((x < 250000))
    select count(*) from big => 0
    insert into big select range from range(200000)
    update big set x = x + 100000 !! CHECK((x < 250000))
    select sum(x) from big => 19999900000
    begin; insert into big values (1); savepoint s
    insert into big values (250000) !! CHECK
    rollback to s; commit; select count(*) from big => 200001
    create table m (k int primary key, v int check (v < 10)); insert into m values (1, 9)
    insert into m values (1, 1) on conflict (k) do update set v = m.v + excluded.v !! CHECK((v < 10))
    merge into m using (select 1 k) s on m.k = s.k when matched then update set v = 50 !! CHECK((v < 10))
    select * from m => 1,9
    create table bad (x int check (nextval('q') > 0)) !! a CHECK cannot use a sequence
    create table bad (x int check (x > (select 1))) !! Error
    """)

def keys():
    follow("""
    create table p (id int primary key, name varchar unique)
    create table c (id int primary key, x int references p on delete cascade on update cascade, y varchar references p (name) on delete set null on update set null, z int default 1 references p (id) on delete set default)
    insert into p values (1, 'a'), (2, 'b'), (3, 'c')
    insert into c values (1, 2, 'b', 3), (2, 3, 'a', 2), (3, null, null, null), (4, 1, 'a', 1)
    insert into c values (5, 4, 'a', 1) !! Violates foreign key constraint because key "id: 4" does not exist in the referenced table "p"
    insert into c values (5, 1, 'zz', 1) !! key "name: zz" does not exist
    update p set id = 20 where id = 2 !! is still referenced by a foreign key in table "c"
    update c set z = 1; update p set id = 20, name = 'B' where id = 2
    select * from c => 1,20,,1 | 2,3,a,1 | 3,,,1 | 4,1,a,1
    update c set z = 3 where id = 2; delete from p where id = 3; select * from c => 1,20,,1 | 3,,,1 | 4,1,a,1
    delete from p where id = 1 !! foreign key
    drop table p !! main key table of the table "c"
    alter table p drop constraint p_id_pkey !! CASCADE drops that too
    alter table c drop column x !! Error
    alter table p drop column name !! Error
    truncate p !! foreign key
    alter table p alter id type varchar !! Error
    select count(*) from p => 2
    -- Names can change.
    alter table p rename to nests; alter table nests rename column id to number; alter table c rename column x to nest
    AGAIN
    insert into c values (9, 77, null, null) !! key "number: 77" does not exist in the referenced table "nests"
    update nests set number = 21 where number = 20; select nest from c => 21 | 1 |
    drop table nests cascade; insert into c values (9, 77, 'free', 5); select constraint_type from duckdb_constraints() where table_name = 'c' => NOT NULL | PRIMARY KEY
    -- Adding looks at the rows that are there.
    create table q (id int primary key); insert into q values (77), (1)
    alter table c add foreign key (nest) references q !! key "id: 21"
    delete from c where nest = 21; alter table c add constraint to_q foreign key (nest) references q on delete cascade
    alter table c add foreign key (z) references c (nest) !! no primary key or unique constraint
    delete from q where id = 77; select nest from c => 1 |
    alter table c drop constraint to_q; drop table q
    -- A row of the same statement will do, also in the table itself.
    create table tree (id int primary key, up int references tree on delete cascade on update cascade)
    insert into tree select range, nullif(range, 0) // 2 from range(1000)
    insert into tree values (5000, 5001), (5001, 5000)
    update tree set id = id + 10000 where id < 1000; select count(*), min(up), max(up) from tree where id >= 10000 => 1000,10000,10499
    delete from tree where id = 10001; select count(*) from tree => 3
    delete from tree where id = 5000; select * from tree => 10000,
    -- Two columns, in another order than the key
    create table g (x int, y varchar, primary key (x, y)); create table h (b varchar, a int, n int, foreign key (b, a) references g (y, x) on delete set null on update cascade)
    insert into g values (1, 'one'), (1, 'two'), (2, 'one'); insert into h values ('two', 1, 1), ('one', 1, 2), (null, 9, 3), ('one', 2, 4)
    insert into h values ('two', 2, 5) !! foreign key
    update g set y = 'uno' where x = 1 and y = 'one'; delete from g where x = 2; select * from h => two,1,1 | uno,1,2 | ,9,3 | ,,4
    -- A key may go if it is back at the end.
    create table k (id int primary key, v int); create table l (id int references k); insert into k values (1, 1), (2, 2); insert into l values (1), (2)
    update k set id = 3 - id; select * from k => 1,2 | 2,1
    insert or replace into k values (1, 9); select * from k => 1,9 | 2,1
    merge into k using (values (1), (2)) s(i) on k.id = s.i when matched and i = 2 then delete !! is still referenced
    begin; delete from l where id = 2; delete from k where id = 2; rollback; select count(*) from k, l => 4
    begin
    delete from k !! is still referenced
    rollback; select count(*) from k => 2
    -- Circles
    create table a1 (id int primary key); create table b1 (id int primary key references a1 on update cascade); alter table a1 add foreign key (id) references b1 on update cascade
    insert into a1 values (1) !! foreign key
    create table r (id int primary key, other int references r on update cascade)
    insert into r values (1, 2), (2, 1); update r set id = id + 1; select * from r => 2,3 | 3,2
    create table o (x int references k (id) on delete restrict); insert into o values (1); delete from l; delete from k where id = 1 !! is still referenced
    create temp table w (x int references k) !! temporary
    """)

def numbers():
    follow("""
    create table t (id serial primary key, v varchar); insert into t (v) values ('a'), ('b'); insert into t values (default, 'c'), (10, 'd')
    select * from t => 1,a | 2,b | 3,c | 10,d
    insert into t (v) values ('e') returning id => 4
    select currval('t_id_seq'), lastval(), currval(pg_get_serial_sequence('t', 'id')) => 4,4,4
    insert into t values (null, 'x') !! cannot be null
    insert into t values (5, 'x'); insert into t (v) values ('y') !! Duplicate key
    insert into t (v) values ('z') returning id => 6
    select setval(pg_get_serial_sequence('t', 'id'), max(id)) from t => 10
    insert into t (v) values ('e') returning id => 11
    AGAIN
    select lastval() !! lastval is not yet defined in this session
    select currval('t_id_seq') !! not yet defined in this session
    -- Numbers stay used after a mistake and after ROLLBACK, but not after the file is opened again.
    begin; insert into t (v) values ('f'); rollback; insert into t (v) values ('g') returning id => 13
    insert into t (v) values (repeat('x', 3)::int) !! Error
    AGAIN
    insert into t (v) values ('h') returning id => 14
    drop sequence t_id_seq !! Dependency Error
    truncate t; insert into t (v) values ('i') returning id => 15
    truncate t restart identity; insert into t (v) values ('j') returning id => 1
    truncate t continue identity; insert into t (v) values ('k') returning id => 2
    alter table t rename to u; alter table u rename column id to n; insert into u (v) values ('l') returning n => 3
    create table t (id bigserial, v int); insert into t (v) values (1) returning id => 1
    drop table t; drop table u; select count(*) from duckdb_sequences() => 0
    -- IDENTITY
    create table a (id int generated always as identity (start with 10 increment by 5), v int); create table d (v int, id int generated by default as identity primary key)
    insert into a (v) values (1), (2); insert into a values (default, 3); select * from a => 10,1 | 15,2 | 20,3
    insert into a values (1, 1) !! GENERATED ALWAYS
    insert into a overriding system value values (1, 4); update a set id = 3 !! GENERATED ALWAYS
    update a set id = default where v = 4; select id from a => 10 | 15 | 20 | 25
    insert into d values (1, 9), (2, default); insert into d (v) values (3); select * from d => 1,9 | 2,1 | 3,2
    insert into a select range, range from range(3) !! GENERATED ALWAYS
    insert into a (v) select range from range(200000); select count(distinct id), max(id) - min(id) from a => 200004,1000015
    alter table a drop column id; select sequence_name from duckdb_sequences() => d_id_seq
    alter table d add column more serial; select more, v from d => 1,1 | 2,2 | 3,3
    -- Sequences of one's own
    create sequence s increment 10 minvalue 0 maxvalue 30 start 10 cycle
    select nextval('s') from range(5) => 10 | 20 | 30 | 0 | 10
    select setval('s', 25), nextval('s') => 25,0
    select setval('s', 20, false), nextval('s') => 20,20
    select setval('s', 31) !! out of bounds
    alter sequence s no cycle; select nextval('s') => 30
    select nextval('s') !! reached maximum value of sequence "s" (30)
    alter sequence s restart; select nextval('s') => 10
    alter sequence s restart with 7 increment by 1 no maxvalue; select nextval('s') => 7
    create table e (x int default nextval('s')); alter sequence s rename to "S 2"; insert into e default values; select x from e => 8
    drop sequence "S 2" cascade; insert into e default values; select x from e => 8 |
    create sequence o owned by e.x; drop table e; select nextval('o') !! does not exist
    create sequence o; begin read only
    select nextval('o') !! READ ONLY
    rollback
    create function next_o() as nextval('o'); select next_o() from range(3) => 1 | 2 | 3
    create sequence if not exists o; create sequence o !! already exists
    create table bad (x varchar generated always as identity) !! Error
    """)
    with tempfile.TemporaryDirectory() as d:  # a file that may only be read
        subprocess.run([DUCK, d + "/t.bdb", "-c", "create sequence s; select nextval('s')"], check=True, capture_output=True)
        p = subprocess.run([DUCK, "-readonly", d + "/t.bdb", "-c", "select nextval('s')"], capture_output=True, text=True)
        assert p.returncode and "Error" in p.stderr, p

ALL_KINDS = """create function odd(x) as x % 2 = 1; create sequence own start 5 increment by 3 cycle maxvalue 50;
create table p (a int, b varchar, id int primary key, unique (b, a), check (odd(id)));
create table kid (id bigserial primary key, a int, b varchar, "My col" decimal(5,2) check ("My col" > 0), c int references p on delete cascade, n bigint generated always as identity (start 7), m int default nextval('own'), check (a + length(b) > 1), constraint odd_one check (kid.a % 2 = 1), constraint "to P" foreign key (b, a) references p (b, a) on update set null on delete set default);
create table x (i int primary key, "select" int generated by default as identity); create table y (i int primary key references x); alter table x add foreign key (i) references y; alter table x add constraint again foreign key (i) references x;
create sequence "other one" owned by x.i; create index by_c on kid (c); create view v as select * from kid; create table plain (a int not null default 3)"""

def schema():
    """What .schema prints makes the same database again, also if it is done twice."""
    with tempfile.TemporaryDirectory() as d:
        def run(name, *given):
            p = subprocess.run([DUCK, f"{d}/{name}.bdb", *given[:-1]], input=given[-1], capture_output=True, text=True)
            assert p.returncode == 0, p.stderr
            return p.stdout
        run("one", ALL_KINDS + ";\n")
        first = run("one", ".schema\n")
        for w in ("BIGSERIAL", "GENERATED ALWAYS AS IDENTITY (START 7)", "ON UPDATE SET NULL ON DELETE SET DEFAULT", 'CONSTRAINT "to P"', "ALTER TABLE", "OWNED BY x.i"): assert w in first, first
        run("two", first)
        assert sorted(run("two", ".schema\n").splitlines()) == sorted(first.splitlines())
        look = "select table_name, constraint_type, constraint_text, constraint_name, constraint_column_names, referenced_column_names from duckdb_constraints() order by all; select sequence_name, start_value, increment_by, max_value, cycle from duckdb_sequences() order by all; select table_name, column_name, data_type, column_default, is_nullable, is_identity, identity_generation from information_schema.columns order by all;\n"
        a, b = run("one", "-csv", look), run("two", "-csv", look)
        assert a.replace("one", "") == b.replace("one", ""), f"{a}\n{b}"

def fast():
    """Changes of single rows cost little more with rules than without. Both take turns, so that a busy machine slows both down."""
    with tempfile.TemporaryDirectory() as d:
        s, rounds, took = Ours(d + "/t.bdb"), 40, {"with": 0, "without": 0}
        for k in took:
            rules = k == "with"
            for q in (f"create table p_{k} (id int primary key, n int)", f"create table c_{k} (id int primary key, p int{f' references p_{k} on delete cascade' if rules else ''}, n int{' check (n >= 0)' if rules else ''})", f"create index by_p_{k} on c_{k} (p)",
                      f"insert into p_{k} select range, 0 from range(1000000)", f"insert into c_{k} select range, range % 900000, 1 from range(2000000)"): says(s, q, [])
        says(s, "begin", [])
        for i in range(rounds):
            for k in took:
                since = time.time()
                says(s, f"insert into c_{k} values ({3000000 + i}, {i}, 1)", [])
                says(s, f"delete from p_{k} where id = {900000 + i}", [])
                says(s, f"update c_{k} set n = n + 1 where id = {i}", [])
                took[k] += time.time() - since
        says(s, "delete from p_with where id = 1000 returning id", ["1000"])
        says(s, "commit", []); says(s, "select count(*), sum(n) from c_with", [f"{2000000 + rounds - 3},{2000000 + 2 * rounds - 3}"])
        s.leave()
        assert took["with"] < 4 * took["without"], f"{rounds} rounds: {took}"
        return f" ({took['with'] / took['without']:.1f} times as long with rules)"

def several():
    """Programs that share a file never get the same number, whatever happens to them."""
    with tempfile.TemporaryDirectory() as d:
        db = d + "/t.bdb"
        subprocess.run([DUCK, db, "-c", "create table t (id serial primary key, who int, n int); create sequence s"], check=True, capture_output=True)
        def work(k):
            text = "".join(f"insert into t (who, n) select {k}, nextval('s') from range({1 + i % 3}); " + ("begin; insert into t (who, n) values (0, nextval('s')); rollback; " if i % 4 == 0 else "") for i in range(12))
            p = subprocess.Popen([DUCK, db, "-c", "set lock_timeout = '60s'; " + text], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            if k % 5 == 4: time.sleep(random.random() / 2); p.kill()
            return p.communicate()[1], p.returncode
        with ThreadPoolExecutor(6) as pool: done = list(pool.map(work, range(1, 25)))
        for k, (said, code) in enumerate(done, 1): assert code == 0 or (k % 5 == 4 and code == -signal.SIGKILL), said
        s = Ours(db)
        says(s, "select count(*) = count(distinct id) and count(*) = count(distinct n) and count(*) >= 19 * 24 from t", ["true"])
        says(s, "select count(*) from (select who, count(*) c from t where who % 5 <> 4 group by who) where c = 24", ["19" if 24 % 5 == 4 else str(sum(k % 5 != 4 for k in range(1, 25)))])
        says(s, "insert into t (who, n) values (99, nextval('s'))", [])
        says(s, "select count(*) from t where who = 99 and id = (select max(id) from t) and n = (select max(n) from t)", ["1"])
        s.leave()

def files():
    """Files with rules in them have a format of their own, so that older programs do not open and break them."""
    def form(f): b = pathlib.Path(f).read_bytes(); return {b[i:i + 8] for i in (0, 4096) if b[i:i + 5] == b"BDUCK"} or {b[:8]}
    with tempfile.TemporaryDirectory() as d:
        for i, (make, drop) in enumerate((("create table t (x int check (x > 0))", "alter table t drop constraint t_x_check"), ("create table t (x int references p)", "alter table t drop constraint t_x_id_fkey"), ("create sequence s", "drop sequence s"), ("create table t (x serial)", "drop table t"))):
            f = f"{d}/{i}.bdb"
            def run(*qs):
                for q in qs: subprocess.run([DUCK, f, "-c", q], check=True, capture_output=True)
            run("create table p (id int primary key)", "checkpoint", "checkpoint"); assert b"BDUCK009" in form(f), form(f)
            run(make, "checkpoint", "checkpoint"); assert form(f) == {b"BDUCK00A"}, form(f)
            run(drop, "checkpoint", "checkpoint"); assert form(f) == {b"BDUCK009"}, form(f)
        f = f"{d}/temp.bdb"  # Those of temporary tables are not in the file.
        subprocess.run([DUCK, f, "-c", "create table t (x int); create temp table u (x serial check (x > 0)); create temp sequence s; insert into u default values"], check=True, capture_output=True)
        subprocess.run([DUCK, f, "-c", "checkpoint; checkpoint"], check=True, capture_output=True)
        assert b"BDUCK00A" not in form(f), form(f)

# ---------------------------------------------------------------- random changes

class Broken(Exception): pass
Ref = collections.namedtuple("Ref", "table col of to delete update")

class Model:
    """Tables of rows by a number that they keep. The first column is the primary key."""
    def __init__(self, cols, unique, refs, defaults): self.cols, self.unique, self.refs, self.defaults, self.rows, self.n = cols, unique, refs, defaults, {t: {} for t in cols}, 0
    def copy(self): m = Model(self.cols, self.unique, self.refs, self.defaults); m.rows, m.n = {t: dict(r) for t, r in self.rows.items()}, self.n; return m
    def at(self, t, c): return self.cols[t].index(c)
    def put(self, t, new):
        """new: number -> row, or None if it goes. Returns what was there before."""
        rows = self.rows[t]
        old = {k: rows.get(k) for k in new}
        for k, r in new.items():
            if r is None: rows.pop(k, None)
            else: rows[k] = r
        for r in new.values():
            if r is not None and (r[0] is None or r[0] == 13): raise Broken  # NOT NULL and CHECK (id <> 13)
        for c in self.unique[t]:
            i = self.at(t, c); all = [r[i] for r in rows.values() if r[i] is not None]
            if len(all) != len(set(all)): raise Broken
        return old
    def change(self, t, new):
        """The same, with what the foreign keys say. Fails if they do not hold after that."""
        todo = [(t, self.put(t, new), new)]
        while todo:
            t, old, new = todo.pop(0)
            for to in self.unique[t]:
                i = self.at(t, to)
                moved = {o[i]: None if new[k] is None else new[k] for k, o in old.items() if o is not None and o[i] is not None and (new[k] is None or new[k][i] != o[i])}
                for f in self.refs:
                    if (f.of, f.to) != (t, to) or not moved: continue
                    j, then = self.at(f.table, f.col), {}
                    for k, r in self.rows[f.table].items():
                        if r[j] not in moved: continue
                        gone = moved[r[j]] is None
                        what = f.delete if gone else f.update
                        if what in ("no action", "restrict"): continue
                        then[k] = None if gone and what == "cascade" else r[:j] + ({"cascade": gone or moved[r[j]][i], "set null": None, "set default": self.defaults.get((f.table, f.col))}[what],) + r[j + 1:]
                    if then: todo.append((f.table, self.put(f.table, then), then))
        for f in self.refs:
            have, j = {r[self.at(f.of, f.to)] for r in self.rows[f.of].values()}, self.at(f.table, f.col)
            if any(r[j] is not None and r[j] not in have for r in self.rows[f.table].values()): raise Broken

ACTIONS = ["no action", "restrict", "cascade", "cascade", "set null", "set default"]
COLS = {"p": ["id", "u", "up"], "c": ["id", "a", "b"], "e": ["id", "n"], "d": ["id", "c", "a"]}

def change(r, m):
    """A statement, and the model after it, or None if it has to fail."""
    t, after = r.choices("pced", [4, 4, 1, 2])[0], m.copy()
    cols, rows, wide = COLS[t], after.rows[t], r.choice([30, 30, 60])
    some = lambda c: sorted({x[after.at(f.of, f.to)] for f in m.refs if (f.table, f.col) == (t, c) for x in after.rows[f.of].values()} - {None}) or [None]
    def value(c):
        x = r.random()
        if x < .03: return r.randrange(90)
        if any((f.table, f.col) == (t, c) for f in m.refs): return None if x < .2 and c != "id" else r.choice(some(c))
        return r.randrange(wide) if c == "id" else None if x < .2 else 100 + r.randrange(wide)
    text = lambda x: "null" if x is None else str(x)
    x = r.random()
    if x < .5 or not rows:
        new = [tuple(value(c) for c in cols) for _ in range(r.choice([1, 1, 2, 3, 6]))]
        if r.random() < .5:  # so that not most of them fail
            used = {q[0] for q in rows.values()}
            new = [n for i, n in enumerate(new) if n[0] not in used and n[0] not in [q[0] for q in new[:i]]] or new[:1]
        q = f"insert into {t} values " + ", ".join("(" + ", ".join(map(text, n)) + ")" for n in new)
        then = {after.n + i: n for i, n in enumerate(new)}; after.n += len(new)
    elif x < .55 and t in "cd":
        lo, n = 1000 * r.randint(1, 9), r.choice([50, 3000])
        have = some(cols[1])
        q = f"insert into {t} select {lo} + range, ([{', '.join(map(text, have))}]::int[])[range % {len(have)} + 1], null from range({n})"
        then = {after.n + i: (lo + i, have[i % len(have)], None) for i in range(n)}; after.n += n
    else:
        c, mod = r.choice(cols), r.choice([1, 2, 3, 7, 7])
        rest = r.randrange(mod)
        i = cols.index(c)
        hit = {k: v for k, v in rows.items() if v[i] is not None and v[i] % mod == rest}
        where = f"({c} % {mod} + {mod}) % {mod} = {rest}"
        if r.random() < .5 and hit: v = r.choice(list(hit.values()))[i]; hit = {k: x for k, x in hit.items() if x[i] == v}; where = f"{c} = {v}"
        if x < .75: q, then = f"delete from {t} where {where}", {k: None for k in hit}
        else:
            d = r.choice(cols); j = cols.index(d)
            if r.random() < .5: by = r.choice([1, 1, 2, 7, 30, -1]); q, then = f"update {t} set {d} = {d} + {by} where {where}", {k: v[:j] + (None if v[j] is None else v[j] + by,) + v[j + 1:] for k, v in hit.items()}
            else: to = value(d); q, then = f"update {t} set {d} = {text(to)} where {where}", {k: v[:j] + (to,) + v[j + 1:] for k, v in hit.items()}
    try: after.change(t, then)
    except Broken: return q, None
    return q, after

def script(seed):
    r, said, good = random.Random(seed), [], 0
    a = lambda: (r.choice(ACTIONS), r.choice(ACTIONS))
    refs = [Ref("p", "up", "p", "id", *a()), Ref("c", "a", "p", "id", *a()), Ref("c", "b", "p", "u", *a()), Ref("e", "id", "c", "id", *a()), Ref("d", "c", "c", "id", *a()), Ref("d", "a", "p", "id", *a())]
    # Two ways to the same row can disagree, and then the order counts. That of ours is the order of tables and constraints.
    refs = [f for f in refs if r.random() < .8]
    order = "pced"
    refs.sort(key=lambda f: order.index(f.table))
    defaults = {("c", "a"): 1, ("d", "c"): 2}
    m = Model(COLS, {"p": ["id", "u"], "c": ["id"], "e": ["id"], "d": ["id"]}, refs, defaults)
    with tempfile.TemporaryDirectory() as folder:
        db = folder + "/t.bdb"
        s = Ours(db)
        def ask(q, want):
            said.append(q)
            try: got = s.run(q)
            except AssertionError as e: raise AssertionError(f"script {seed}: {e}\n  " + ";\n  ".join(said))
            if got != want: raise AssertionError(f"script {seed}: {s.said.strip()[:400] if got == FAILED else got[:12]} instead of {want if want == FAILED else want[:12]}\n  " + ";\n  ".join(said))
        try:
            for t, cols in COLS.items():
                parts = []
                for c in cols:
                    f = next((f for f in refs if (f.table, f.col) == (t, c)), None)
                    parts.append(f"{c} int{' primary key check (id <> 13)' if c == 'id' else ' unique' if c == 'u' else ''}{f' default {defaults[t, c]}' if (t, c) in defaults else ''}" + (f" references {f.of} ({f.to}) on delete {f.delete} on update {f.update}" if f else ""))
                ask(f"create table {t} (" + ", ".join(parts) + ")", [])
            for f in refs:
                if r.random() < .4: ask(f"create index {f.table}_{f.col} on {f.table} ({f.col})", [])
            start = None
            for _ in range(45):
                x = r.random()
                if x < .08 and start is None: ask("begin", []); start = m.copy()
                elif x < .14 and start is not None: ask(r.choice(["commit", "commit", "rollback"]), []); m = start if said[-1] == "rollback" else m; start = None
                elif x < .17 and start is None: s.leave(); s = Ours(db); said.append("-- opened again")
                else:
                    if start is not None: ask("savepoint s", [])
                    q, after = change(r, m)
                    ask(q, FAILED if after is None else [])
                    if after is not None: m = after; good += 1
                    elif start is not None: ask("rollback to s", [])
                    for t in COLS: ask(f"select * from {t}", sorted(",".join("" if v is None else str(v) for v in row) for row in m.rows[t].values()))
            if start is not None: ask("commit", [])
            ask("select count(*) from check_indexes() where mistakes > 0", ["0"])
        finally: s.leave() if not sys.exc_info()[0] else s.p.kill()
    return good

def changes(scripts=40, seed=1):
    with ThreadPoolExecutor(8) as pool: good = list(pool.map(script, range(seed * 1000, seed * 1000 + scripts)))
    return f"{scripts} scripts with {sum(good)} changes"

PARTS = [checks, keys, numbers, schema, fast, several, files]
if ARGS[:1] == ["random"]: print(changes(*map(int, ARGS[1:])))
else:
    def timed(p): t = time.time(); more = p(); return f"{p.__name__} {time.time() - t:.1f} s{more or ''}"
    wanted = [p for p in PARTS if not ARGS or p.__name__ in ARGS]
    assert len(wanted) == (len(ARGS) or len(PARTS)), f"parts: {', '.join(p.__name__ for p in PARTS)}"
    with ThreadPoolExecutor(4) as pool: print(", ".join(pool.map(timed, wanted)))
