#!/usr/bin/env python3
"""Random queries over random tables, compared with DuckDB. Usage: fuzz.py [COUNT] [SEED]"""
import pathlib, random, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
sys.argv, args = [sys.argv[0], "none"], sys.argv[1:]
import importlib.util
spec = importlib.util.spec_from_file_location("compare", pathlib.Path(__file__).with_name("compare.py"))
cmp = importlib.util.module_from_spec(spec); spec.loader.exec_module(cmp)

COUNT, SEED = int(args[0]) if args else 1000, int(args[1]) if len(args) > 1 else 1
R = random.Random(SEED)
TABLES = {"small": 40, "mid": 5000, "wide": 200000}
SETUP = "".join(f"""create table {t} as select range as id,
  case when (range * 31) % 7 = 0 then null else (range * 7919) % {max(n // 20, 5)} end as i,
  (range * 104729) % 1000 - 500 as j,
  case when range % 11 = 3 then null else ((range * 37) % 4000) / 8.0 - 100 end as f,
  case when range % 13 = 5 then null when range % 13 = 6 then '' else 'k' || ((range * 17) % {max(n // 50, 7)}) end as s,
  date '2020-01-01' + cast((range * 13) % 900 as int) as d,
  range % 3 = 0 as b,
  case when range % 17 = 2 then null else cast(((range * 7873) % 2000000 - 700000) / 100.0 as decimal(12,2)) end as m,
  cast(((range * 911) % 2001 - 1000) / 1000.0 as decimal(4,3)) as r
from range({n});
""" for t, n in TABLES.items())

INTS, STRS = ["id", "i", "j"], ["s"]
def num(a, depth=0):
    k = R.random()
    if depth > 2 or k < .55: return f"{a}.{R.choice(INTS + ['f', 'm', 'r'])}"
    if k < .7: return str(R.choice([0, 1, 2, 3, 10, 100, -5, 2.5, 0.01, 1.125, '1e-1']))
    if k < .9: return f"({num(a, depth + 1)} {R.choice('+-*')} {num(a, depth + 1)})"
    return R.choice([f"abs({num(a, depth + 1)})", f"round({a}.{R.choice('mr')}, {R.randint(-2, 3)})", f"cast({num(a, depth + 1)} as decimal(18,{R.randint(0, 4)}))", f"{a}.m % 7.5",
                     f"coalesce({a}.i, {num(a, depth + 1)})", f"length({a}.s)", f"year({a}.d)",
                     f"case when {cond(a, depth + 2)} then {num(a, depth + 1)} else {num(a, depth + 1)} end"])
def text(a): return R.choice([f"{a}.s", f"{a}.s", f"upper({a}.s)", f"coalesce({a}.s, 'none')", f"substring({a}.s, 1, 2)", f"{a}.s || 'x'"])
def cond(a, depth=0):
    k = R.random()
    if depth < 3 and k < .3: return f"({cond(a, depth + 1)} {R.choice(['and', 'or'])} {cond(a, depth + 1)})"
    if k < .37: return f"not ({cond(a, depth + 1)})" if depth < 3 else f"{a}.b"
    return [
        lambda: f"{num(a, 2)} {R.choice(['=', '<', '>', '<=', '>=', '<>'])} {num(a, 2)}",
        lambda: f"{a}.{R.choice(INTS)} {R.choice(['=', '<', '>', '<=', '>='])} {R.randint(-20, 300)}",
        lambda: f"{a}.s {R.choice(['=', '<', '>', '<>'])} 'k{R.randint(0, 9)}'",
        lambda: f"{a}.s like '{R.choice(['k1%', '%2', '%k%', '_1', ''])}'",
        lambda: f"{a}.{R.choice(['i', 'f', 's'])} is {R.choice(['', 'not '])}null",
        lambda: f"{a}.i {R.choice(['', 'not '])}in ({', '.join(str(R.randint(0, 9)) for _ in range(3))}{R.choice(['', ', null'])})",
        lambda: f"{a}.s in ('k1', 'k3', '')",
        lambda: f"{a}.d {R.choice(['<', '>='])} date '2021-0{R.randint(1, 9)}-15'",
        lambda: f"{a}.f between {R.randint(-100, 0)} and {R.randint(0, 300)}",
        lambda: f"{a}.m {R.choice(['=', '<', '>', '<=', '>=', '<>'])} {R.randint(-7000, 13000) / R.choice([1, 10, 100, 1000])}",
        lambda: f"{a}.b",
        lambda: f"{a}.i {R.choice(['', 'not '])}in (select y.{R.choice(INTS)} from {R.choice(['small', 'mid'])} y where {cond('y', 3)})",
        lambda: f"{R.choice(['', 'not '])}exists (select 1 from {R.choice(['small', 'mid'])} y where y.i = {a}.{R.choice(INTS)}{R.choice(['', ' and y.j < ' + a + '.j'])})",
    ][R.randrange(11 if depth >= 2 else 13)]()
def agg(a):
    return R.choice([lambda: "count(*)", lambda: f"count({a}.{R.choice(['i', 's', 'f'])})", lambda: f"sum({num(a, 2)})", lambda: f"avg({num(a, 2)})",
        lambda: f"min({R.choice([text, num])(a)})", lambda: f"max({R.choice([text, num])(a)})", lambda: f"count(distinct {a}.{R.choice(['i', 's', 'f', 'd'])})",
        lambda: f"max({a}.d)", lambda: f"sum(case when {cond(a, 2)} then 1 else 0 end)"])()
def query():
    t = R.choice(["small", "mid", "mid", "wide"])
    src, a = f"{t} a", "a"
    joined = R.random() < .45
    if joined:
        u = R.choice(["small", "small", "mid"])
        on = R.choice(["a.i = c.i", "a.id = c.id", "a.s = c.s" if t == "small" else "a.id = c.i", "a.id = c.j and a.b = c.b", "a.i = c.id", "a.i = c.m", "a.m = c.m"])
        if R.random() < .3: on += f" and {cond('c', 2)}" if R.random() < .5 else (" and a.j < c.j")
        src += f" {R.choice(['join', 'left join', 'right join', 'full join'])} {u} c on {on}"
    pickc = lambda: R.choice(["a", "c"]) if joined else "a"
    where = f" where {cond(pickc())}" if R.random() < .6 else ""
    k = R.random()
    if k < .3:
        return f"select {', '.join(agg(pickc()) for _ in range(3))} from {src}{where}"
    if k < .7:
        keys = [R.choice([lambda: f"{pickc()}.{R.choice(['i', 's', 'b', 'd', 'r'])}", lambda: f"{pickc()}.j % 7", lambda: text(pickc())])() for _ in range(R.choice([1, 1, 2]))]
        having = f" having count(*) > {R.randint(1, 4)}" if R.random() < .3 else ""
        return f"select {', '.join(keys)}, {agg(pickc())}, {agg(pickc())} from {src}{where} group by {', '.join(str(i + 1) for i in range(len(keys)))}{having}"
    if k < .85 and not joined:
        w = R.choice(["row_number() over (partition by a.s order by a.id)", "sum(a.j) over (partition by a.b order by a.id)", "rank() over (order by a.i, a.s)",
                      "lag(a.f) over (partition by a.i order by a.id)", "count(*) over (partition by a.i)", "max(a.f) over (partition by a.s)"])
        return f"select * from (select a.id, {w} w from {src}{where}) q order by q.id limit 200"
    if joined: return f"select count(*), sum(a.j), sum(c.j), min(a.s), max(c.s) from {src}{where}"
    return f"select {R.choice(['distinct ', ''])}{text('a')} x, {num('a')} y from {src}{where} order by 1 {R.choice(['', 'desc'])} nulls {R.choice(['first', 'last'])}, 2 nulls last limit {R.randint(1, 60)}"

with tempfile.TemporaryDirectory() as tmp:
    ours, theirs = f"{tmp}/a.bdb", f"{tmp}/a.duckdb"
    for run, db in ((lambda d, q: cmp.ours(d, q, True), ours), (cmp.theirs, theirs)):
        out, err, code = run(db, SETUP)
        assert code == 0, err
    queries = [query() for _ in range(COUNT)]
    def one(p):
        i, q = p
        a, ea, ca = cmp.ours(ours, q)
        b, eb, cb = cmp.theirs_ro(theirs, q)
        if ca and cb: return "both"
        # DuckDB has 128 bits for a DECIMAL and we have 64.
        if "Not implemented" in ea or "64 bits" in ea: return "refused"
        if ca or cb: print(f"FAIL {SEED}/{i}: {'ours: ' + ea if ca else 'only DuckDB fails: ' + eb.splitlines()[0]}\n     {q}", flush=True); return "bad"
        d = cmp.differ(cmp.rows(a), cmp.rows(b), False)
        if d: print(f"FAIL {SEED}/{i}: {d}\n     {q}", flush=True); return "bad"
        return "ok"
    with ThreadPoolExecutor(5) as pool: res = list(pool.map(one, enumerate(queries)))
print(f"{res.count('ok')} match, {res.count('refused')} not supported, {res.count('both')} fail in both, {res.count('bad')} differ")
sys.exit(res.count("bad") > 0)
