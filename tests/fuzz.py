#!/usr/bin/env python3
"""Random queries over random tables, compared with DuckDB. Usage: fuzz.py [COUNT] [SEED] [windows|sorts|wider|lists|structs|json|types|long]
`long` gives the DECIMALs up to 38 digits, also after another part, as in windows+long."""
import csv, pathlib, random, re, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
sys.argv, args = [sys.argv[0], "none"], sys.argv[1:]
import importlib.util
spec = importlib.util.spec_from_file_location("compare", pathlib.Path(__file__).with_name("compare.py"))
csv.field_size_limit(1 << 30)
cmp = importlib.util.module_from_spec(spec); spec.loader.exec_module(cmp)

COUNT, SEED = int(args[0]) if args else 1000, int(args[1]) if len(args) > 1 else 1
R = random.Random(SEED)
PART = args[2] if len(args) > 2 else ""
LONG = PART.endswith("long")
if LONG: PART = PART[:-4].rstrip("+")
WINDOWS = PART == "windows"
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

if LONG:
    # Some row groups have only short values, and the others have both.
    for old, new in ((r"case when range % 17 = 2 then null else cast.*? end as m", "case when range % 17 = 2 then null when range % 5 = 0 or range < {n} * 0.65 then cast(((range * 7873) % 2000000 - 700000) / 100.0 as decimal(38,2)) else cast(((range * 7873) % 200 - 70)::decimal(38,2) * 123456789012345678901.07 as decimal(38,2)) end as m"),
                     (r"cast\(\(\(range \* 911\).*? as r", "cast(case when range % 9 < 7 then cast((range * 911) % 2001 - 1000 as decimal(24,3)) * 0.001 else cast((range * 911) % 201 - 100 as decimal(24,3)) * 1000000000000000000.001 end as decimal(24,3)) as r")):
        sizes = iter(TABLES.values())
        SETUP = re.sub(old, lambda m: new.replace("{n}", str(next(sizes))), SETUP)
        assert not list(sizes), old

if PART == "lists": SETUP += """create table deep as select id, i, j, f, s, d, b, m, r, case when id % 13 = 0 then null else [case when x % 4 = 3 then null else (id * x * 7919) % 11 - 3 end for x in range(id % 7)] end li,
  [s, 'q''r' || i, upper(s), 'a, b'][:id % 5] ls, [f, j / 4.0::double, null][:(id % 5) - 1] lf, case when id % 17 = 1 then null else [m, m + 1, null, m][:id % 6] end lm, [d, null, date '2021-01-01'][:id % 4] ld from mid;
create table deeper as select id, i, li, [li, [id % 3, null], null, []][:id % 5] ll from deep;"""

if PART == "structs": SETUP += """create table recs as select id, i, j, f, s, d, b, m, r, case when id % 11 = 4 then null else {'n': i, 't': s, 'd': d} end p,
  {'x': m, 'y': f, 'in': case when id % 7 = 2 then null else {'a': j % 5, 'b': left(s, 2)} end} q, case when id % 13 = 0 then null else [{'k': i, 'v': s}, null, {'k': j % 9, 'v': 'q''r, ' || i}][:id % 5] end l,
  {'l': case when id % 9 <> 5 then range(id % 4) end, 'S p': [s, null][:id % 3]} w, row(b, r) u from mid;"""

if PART == "json": SETUP += """create table docs as select id, i, j, f, s, d, b, m, r, case when id % 11 = 4 then null else json_object('n', i, 't', s, 'd', d, 'o', json_object('a', j % 5, 'l', [i % 9, null, j], 'm', m)) end o,
  case id % 9 when 0 then to_json(i) when 1 then to_json(s) when 2 then json_array(i % 3, s, b) when 3 then 'null'::json when 4 then to_json(b) when 5 then to_json(f) when 6 then to_json({'k': i % 4, 'v': left(s, 2)}) when 7 then json_object() end x,
  '{"id":' || id || ', "q\\"r": ["' || coalesce(s, 'é') || '", {"z": ' || j || '}],  "e": {}}' t, [to_json(i % 5), null, to_json(s)][:id % 4] l from mid;"""

INTS, STRS = ["id", "i", "j"], ["s"]
def num(a, depth=0):
    k = R.random()
    if depth > 2 or k < .55: return f"{a}.{R.choice(INTS + ['f', 'm', 'r'])}"
    if k < .7: return str(R.choice([0, 1, 2, 3, 10, 100, -5, 2.5, 0.01, 1.125, '1e-1']))
    if k < .9: return f"({num(a, depth + 1)} {R.choice('+-*')} {num(a, depth + 1)})"
    return R.choice([f"abs({num(a, depth + 1)})", f"round({a}.{R.choice('mr')}, {R.randint(-2, 3)})", f"cast({num(a, depth + 1)} as decimal(18,{R.randint(0, 4)}))", f"{a}.m % 7.5",
                     f"coalesce({a}.i, {num(a, depth + 1)})", f"length({a}.s)", f"year({a}.d)",
                     f"case when {cond(a, depth + 2)} then {num(a, depth + 1)} else {num(a, depth + 1)} end", maths(a, depth), maths(a, depth), from_text(a), from_date(a)])
def maths(a, depth):
    x = lambda: num(a, depth + 1)
    return R.choice([lambda: f"{R.choice(['sin', 'cos', 'atan', 'tanh', 'cbrt', 'radians', 'asinh'])}({x()})", lambda: f"trunc({x()})", lambda: f"even({a}.{R.choice('fmrj')})",
        lambda: f"trunc({a}.{R.choice('mr')}, {R.randint(-2, 3)})", lambda: f"trunc({a}.f, 1)", lambda: f"atan2({a}.f, {a}.j)", lambda: f"fmod({x()}, {R.choice(['3', '-7.5', '0.3'])})", lambda: f"fdiv({x()}, {R.choice([4, -9])})",
        lambda: f"({a}.{R.choice(INTS)} {R.choice('&|')} {R.choice(['7', '-16', a + '.j'])})", lambda: f"xor({a}.i, {a}.j)", lambda: f"~{a}.j", lambda: f"({a}.id << {R.randint(0, 20)})", lambda: f"({a}.j >> {R.randint(0, 9)})",
        lambda: f"bit_count({a}.j)", lambda: f"gcd({a}.i, {a}.j)", lambda: f"lcm({a}.i, 12)", lambda: f"{a}.j ^ 2", lambda: f"log(2, {a}.id + 1)", lambda: f"if({cond(a, 3)}, {x()}, {x()})", lambda: f"factorial(({a}.id % 15)::int)"])()
def from_text(a): return R.choice([f"strpos({a}.s, '1')", f"levenshtein({a}.s, 'k12')", f"ascii({a}.s)", f"strlen({a}.s || 'é')", f"unicode(right({a}.s, 1))", f"bit_length({a}.s)"])
def from_date(a):
    unit = R.choice(["year", "quarter", "month", "week", "day", "hour", "decade", "isoyear", "yearweek"])
    return R.choice([f"date_diff('{unit}', {a}.d, date '2021-02-28')", f"date_sub('{unit}', {a}.d, date '2021-02-28')", f"date_part('{R.choice(['yearweek', 'isoyear', 'doy', 'isodow', 'epoch', 'julian', 'century', 'week'])}', {a}.d)", f"epoch_ms({a}.d)", f"day(last_day({a}.d))"])
def text(a):
    if R.random() < .5: return R.choice([f"{a}.s", f"{a}.s", f"upper({a}.s)", f"coalesce({a}.s, 'none')", f"substring({a}.s, 1, 2)", f"{a}.s || 'x'"])
    return R.choice([f"reverse({a}.s)", f"left({a}.s, {R.randint(-2, 3)})", f"right({a}.s, {R.randint(-2, 3)})", f"lpad({a}.s, {R.randint(0, 6)}, 'é-')", f"rpad({a}.s, ({a}.id % 5)::int, 'xy')", f"split_part({a}.s, '1', {R.choice([1, 2, -1])})",
        f"replace({a}.s, 'k', '<k>')", f"translate({a}.s, '012k', 'ab')", f"concat_ws('-', {a}.s, {a}.i, {a}.d)", f"trim({a}.s, 'k1')", f"substr({a}.s, {a}.j % 4, {R.choice([2, -2])})", f"md5({a}.s)", f"hex({a}.s)", f"to_base({a}.id, {R.choice([2, 7, 36])})", f"chr((97 + {a}.id % 26)::int)",
        f"dayname({a}.d)", f"monthname({a}.d)", f"strftime({a}.d, '{R.choice(['%Y-%m', '%d %b %y', '%G-W%V', '%U|%W|%j', '%A %-d'])}')", f"date_trunc('{R.choice(['week', 'month', 'quarter', 'isoyear', 'decade'])}', {a}.d)::varchar", f"time_bucket(interval {R.choice(['5 day', '2 week', '5 month'])}, {a}.d)::varchar", f"strptime(strftime({a}.d, '%d/%m/%Y'), '%d/%m/%Y')::varchar"])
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
        lambda: f"max({a}.d)", lambda: f"sum(case when {cond(a, 2)} then 1 else 0 end)", lambda: kept(a), lambda: kept(a)])()
def kept(a):
    """Aggregates that keep rows. mode(), any_value() and ties are left out: DuckDB's answer varies."""
    some = R.choice(["", "", f" filter (where {cond(a, 2)})"])
    return R.choice([lambda: f"md5(string_agg({text(a)}, '{R.choice([',', '', ' | '])}' order by {R.choice(['', a + '.b desc, ', a + '.f nulls first, '])}{a}.id){some})", lambda: f"md5(string_agg(distinct {a}.s, ',' order by {a}.s))", lambda: f"median({num(a, 2)}){some}", lambda: f"median({a}.{R.choice(['d', 's'])}){some}",
        lambda: f"quantile_cont({num(a, 2)}, {R.choice([0, 0.1, 0.25, 0.99, 1])}){some}", lambda: f"quantile_disc({R.choice([num, text])(a)}, {R.choice([0, 0.1, 0.5, 0.75, 1])}){some}", lambda: f"bool_{R.choice(['and', 'or'])}({cond(a, 2)})", lambda: f"count_if({cond(a, 2)})",
        lambda: f"arg_{R.choice(['min', 'max'])}({R.choice([a + '.s', a + '.f', a + '.d', num(a, 2)])}, {R.choice(['', '-'])}{a}.id){some}", lambda: f"product(1 + {a}.r / 1000){some}"])()
def window(a):
    """A window call whose answer does not depend on how ties are ordered."""
    part = R.choice(["", "", f"partition by {a}.{R.choice(['s', 'i', 'b', 'd', 'r'])} ", f"partition by {a}.b, {a}.j % 7 "])
    down = lambda: R.choice(["", " desc"]) + R.choice(["", " nulls first"])
    unit = R.choice(["rows", "rows", "range", "groups", "none"])
    ends = {"rows": lambda: R.choice(["0", "1", "2", "5", "30", "700", f"abs({a}.j) % 9"]), "groups": lambda: R.choice(["0", "1", "3", "40"]),
            "range": lambda: R.choice(["0", "1", "2.5", "20", "300"])}.get(unit)
    order = f"order by {R.choice([f'{a}.i', f'{a}.s', f'{a}.d', f'{a}.f', f'{a}.m', f'{a}.j', f'{a}.b'])}{down()}, {a}.id{down()}" if unit in ("rows", "none") else f"order by {a}.{R.choice(['i', 'j', 'f', 'm', 'r', 'id'])}{down()}"
    if unit == "range" and R.random() < .3: order = f"order by {a}.d{down()}"; ends = lambda: R.choice(["3", "interval 2 week", "interval 1 month", "0"])
    lo, hi = sorted((R.randrange(5), R.randrange(5)))
    lo, hi = min(lo, 3), max(hi, 1)
    if (lo, hi) == (3, 2): hi = 3
    word = lambda k: ["unbounded preceding", f"{ends()} preceding", "current row", f"{ends()} following", "unbounded following"][k]
    frame = "" if unit == "none" else f" {unit} between {word(lo)} and {word(hi)}"
    calls = ["count(*)", f"count({a}.i)", f"sum({a}.j)", f"sum({a}.m)", f"avg({a}.i)", f"avg({a}.f)", f"sum({a}.f)", f"min({a}.f)", f"max({a}.s)", f"min({a}.s)", f"max({a}.m)", f"min({a}.d)", f"stddev({a}.f)", f"var_pop({a}.j)", f"max({num(a, 2)})",
             f"median({a}.f)", f"median({a}.m)", f"quantile_cont({a}.j, 0.3)", f"quantile_disc({a}.s, 0.7)", f"arg_max({a}.s, {a}.id)", f"arg_min({a}.f, -{a}.id)", f"bool_and({a}.b)", f"bool_or({a}.i > 3)", f"product(1 + {a}.r / 1000)", f"count_if({a}.b)"]
    if unit == "rows" and lo > 0 and hi < 4: calls += [f"string_agg({a}.s, ',')"] * 4
    if unit in ("rows", "none"): calls += [f"first_value({a}.s)", f"last_value({a}.f)", f"nth_value({a}.i, {R.randint(1, 4)})", f"any_value({a}.i)"]
    if unit == "none": calls = ["row_number()", "rank()", "dense_rank()", "percent_rank()", "cume_dist()", f"ntile({R.randint(1, 50)})", f"lag({a}.f, {R.randint(-1, 40)})", f"lead({a}.s, {R.randint(0, 3)}, 'none')", f"lag({a}.i, 1, {a}.j)"] + calls
    return f"{R.choice(calls)} over ({part}{order}{frame})"
def sort():
    """A full sort, compared row by row. Ties are broken by id."""
    keys = ["a.i", "a.j", "a.f", "a.s", "a.d", "a.b", "a.m", "a.r", "a.j % 3", "a.s || ' ' || a.j", "'the same start for all ' || a.s", "a.f * a.j", "case when a.b then a.f end", "case when a.j < 0 then a.s end", "null::varchar",
            "case when a.b then 'a long shared start, ' else '' end || a.j % 50 || ', and more: ' || a.i", "a.id * 4611686018427 - 400000000000000000", "a.d::timestamp", "case when a.id % 1000 = 0 then a.s end", "repeat('ab', (a.id % 9)::int)", "-a.f", "0.0 * a.f"]
    order = ", ".join(f"{k}{R.choice(['', ' desc'])}{R.choice(['', ' nulls first'])}" for k in R.sample(keys, R.randint(1, 4)))
    return f"select a.id from {R.choice(['mid', 'wide', 'wide'])} a order by {order}, a.id{R.choice(['', ' desc'])} -- ordered"
def shared():
    """Joins that merge the columns both sides share."""
    t, u = R.choice([("small", "small"), ("small", "mid"), ("mid", "small"), ("wide", "small")])
    kind = R.choice(["", "left ", "right ", "full ", "full "])
    cols = R.choice([["i"], ["id"], ["id"], ["i", "b"], ["id", "s"], ["d", "b"], ["r"]])
    right = f"(select {', '.join(cols)}, j jj, s ss, f ff from {u} where id % {R.randint(2, 5)} <> 0) c"
    left = f"(select {', '.join(cols)}, j aj, m am from {t} where j % {R.randint(2, 5)} <> 0) a"
    src = f"{left} {R.choice([f'natural {kind}join {right}', f'{kind}join {right} using (' + ', '.join(cols) + ')'])}"
    where = R.choice(["", "", f" where {cols[0]} is not null", " where jj > 0 or aj < 0"])
    if R.random() < .4: return f"select {cols[0]}, count(*), sum(aj), max(ss) from {src}{where} group by {cols[0]}"
    if R.random() < .5: return f"select count(*), {', '.join(f'count({c}), min({c}), max({c}), count(a.{c}), count(c.{c})' for c in cols)}, sum(aj), sum(jj) from {src}{where}"
    return f"select * from {src}{where} order by {', '.join(cols)}, aj, jj, am, ss, ff limit 200"
def link(u, a, plain=False):
    """What ties the rows of `u` in a subquery to a row of `a` around it."""
    same = lambda: R.choice([f"{u}.i = {a}.i", f"{u}.s = {a}.s", f"{u}.id = {a}.i", f"{u}.b = {a}.b", f"{u}.i = {a}.id % 9", f"{u}.i + 1 = {a}.i", f"{u}.i is not distinct from {a}.i", f"{u}.d = {a}.d"])
    if plain or R.random() < .5: return same()
    return f"{same()} and {R.choice([f'{u}.j < {a}.j', f'{u}.id <> {a}.id', f'{u}.f > {a}.f', f'{u}.j + {a}.j > 0', cond(u, 3), cond(a, 3)])}" if R.random() < .8 else R.choice([f"{u}.j < {a}.j", f"{u}.f > {a}.f - 50", f"({u}.i = {a}.i or {u}.s = {a}.s)"])
def inner(a, depth=0):
    """A subquery with one value for each row of `a`."""
    u, x = f"u{depth}", R.choice(["small", "small", "mid"])
    where = f"where {link(u, a)}{R.choice(['', f' and {cond(u, 3)}'])}"
    if depth < 1 and R.random() < .2: where += f" and {u}.j {R.choice('<>')} {inner(u, depth + 1)}"
    if depth < 1 and R.random() < .1: where += f" and {u}.j {R.choice('<>')} (select avg(v.j) from small v where v.i = {u}.i and v.j <> {a}.j)"
    col, by = f"{u}.{R.choice('ijfm')}", f"{u}.{R.choice(['id', 'j, ' + u + '.id', 'f desc nulls last, ' + u + '.id'])}"
    return R.choice([
        lambda: f"(select {R.choice(['count(*)', f'count({col})', f'sum({col})', f'max({col})', f'coalesce(sum({col}), -1)', f'count(distinct {col}) + 1', f'min({col}) + {a}.id', f'sum({u}.j * {a}.j)', f'median({u}.f)', f'arg_max({u}.i, {u}.id)'])} from {x} {u} {where})",
        lambda: f"(select {col} from {x} {u} {where} order by {by} limit 1{R.choice(['', ' offset 1'])})",
        lambda: f"(select count(*) from {x} {u} {where} having count(*) > {R.randint(0, 5)})",
        lambda: f"(select sum(n) from (select {u}.{R.choice(['b', 'i'])}, count(*) n from {x} {u} {where} group by 1) q)",
        lambda: f"(select max(n) from (select row_number() over (order by {by}) * {u}.j n from {x} {u} {where}) q)",
        lambda: f"(select count(*) from (select distinct {u}.i, {u}.b from {x} {u} {where}) q)",
        lambda: f"(select sum(y) from (select {u}.i y from {x} {u} {where} {R.choice(['union all', 'union', 'except', 'intersect'])} select w.j % 9 from small w where {link('w', a, True)}) q)",
        lambda: f"(select count(w.id) from {x} {u} {R.choice(['join', 'left join'])} small w on {u}.i = w.i{R.choice(['', f' and w.j < {a}.j'])} {where})"])()
def member(a):
    """IN, EXISTS, ANY and ALL, as a condition or as a value."""
    u, x = "u", R.choice(["small", "mid"])
    where = f"where {R.choice([link(u, a), link(u, a), cond(u, 3)])}"
    return R.choice([lambda: f"{a}.{R.choice(['i', 'j', 'id'])} {R.choice(['', 'not '])}in (select {u}.{R.choice(['i', 'j', 'id'])} from {x} {u} {where}{R.choice(['', f' order by {u}.id limit 5'])})", lambda: f"{R.choice(['', 'not '])}exists (select 1 from {x} {u} {where})",
        lambda: f"{a}.{R.choice('ijf')} {R.choice(['=', '<>', '<', '<=', '>', '>='])} {R.choice(['any', 'all'])} (select {u}.{R.choice('ijf')} from {x} {u} {where})"])()
def wider():
    t = R.choice(["small", "small", "mid"])
    k = R.random()
    if k < .3: return f"select a.id, {inner('a')} x{R.choice(['', ', ' + inner('a') + ' y', ', ' + member('a') + ' y'])} from {t} a{R.choice(['', f' where {cond(chr(97))}', f' where {member(chr(97))}'])}"
    if k < .42: return f"select {R.choice(['count(*), sum(a.j)', 'a.id'])} from {t} a where {member('a')} {R.choice(['and', 'or'])} {R.choice([member, lambda a: cond(a, 2)])('a')}"
    if k < .5: return f"select a.i, count(*), sum({inner('a')}) from {t} a group by a.i having count(*) > (select count(*) from small u where u.i = a.i)"
    if k < .6:
        kind = R.choice([", lateral", "cross join lateral", "left join lateral"])
        lateral = R.choice([f"select u.id uid, u.j uj from small u where {link('u', 'a')} order by u.id limit {R.randint(1, 3)}", f"select count(*) uid, sum(u.j) uj from small u where {link('u', 'a')}", f"select u.id uid, u.j + a.j uj from small u where {link('u', 'a')}"])
        return f"select a.id, uid, uj from {t} a {kind} ({lateral}) q{chr(32) + 'on true' if kind.startswith('left') else ''}"
    if k < .75:
        u, by = R.choice(["small", "mid", "wide"]), R.choice(["j", "f", "id", "d", "m"])
        keys = R.choice(["", "a.i = c.i and ", "a.s = c.s and ", "a.b = c.b and a.i = c.i and "])
        more = R.choice(["", "", f" and {cond('c', 3)}", " and (a.id + c.id) % 3 = 0"]) if u != "wide" else ""
        # Only one row on the right may be the closest.
        right = f"(select *, row_number() over (partition by i, {by} order by id) one, row_number() over (partition by {by} order by id) sole from {u}) c"
        kind = R.choice(["", "left ", "", "left ", "right ", "full "]) if not more else R.choice(["", "left "])
        right = f"(select * from {right} where {'one' if 'a.i' in keys else 'sole'} = 1) c"
        return f"select a.id, c.id from {t} a asof {kind}join {right} on {keys}a.{by} {R.choice(['>=', '>', '<', '<='])} c.{by}{more}"
    if k < .83:
        n, step = R.randint(2, 9), R.choice(["(x * 3 + 1) % 97", "(x * x + 7) % 211", "x + 5"])
        return R.choice([f"with recursive r(x) as (select id from small where {cond('small', 3)} union select {step} from r where x < 500) select count(*), sum(x), max(x) from r",
            f"with recursive r(x, n) as (select id, 0 from small a where {cond('a', 3)} union all select c.id, n + 1 from r join small c on c.i = r.x % 8 where n < {n % 4} and c.id % 3 = 0) select n, count(*), sum(x) from r group by n",
            f"with recursive r(x) as (select i from small union select c.i from r join mid c on c.id = r.x * {n}) select x from r"])
    if k < .93:
        keys = R.sample(["a.i", "a.s", "a.b", "a.j % 3", "year(a.d)"], 3)
        sets = R.choice([f"rollup ({', '.join(keys)})", f"cube ({', '.join(keys)})", f"grouping sets (({keys[0]}, {keys[1]}), ({keys[2]}), ())", f"{keys[0]}, rollup ({keys[1]}, {keys[2]})"])
        return f"select {', '.join(keys)}, grouping({', '.join(keys)}), {agg('a')}, {agg('a')} from {t} a where {cond('a', 2)} group by {sets}"
    if k < .97:
        call = lambda: R.choice([lambda: f"{R.choice(['corr', 'covar_pop', 'covar_samp', 'regr_slope', 'regr_intercept', 'regr_r2', 'regr_count', 'regr_sxy'])}(a.{R.choice('fjm')}, a.{R.choice('ij')})", lambda: f"{R.choice(['skewness', 'kurtosis', 'sem', 'mad', 'entropy', 'geomean'])}(abs(a.{R.choice('fj')}) + 1)", lambda: f"bit_{R.choice(['and', 'or', 'xor'])}(a.{R.choice(INTS)})"])()
        return f"select a.b, a.i, {call()}, {call()}, {call()} from {t} a group by 1, 2"
    return f"pivot (select i, b, j, s from {t} where i < 6) on {R.choice(['b', 'i'])} using {R.choice(['sum(j)', 'count(*)', 'max(s)', 'sum(j) as x, count(*) as n'])} group by {R.choice(['s', 's, b'])}"
KINDS = {"li": "int", "lf": "float", "lm": "dec", "ls": "text", "ld": "date"}
def elem(a, k): return R.choice({"li": [f"{a}.i", f"{a}.j", "2", "null", "-3"], "lf": [f"{a}.f", "0.5::double", "null"], "lm": [f"{a}.m", "1.5", "null"], "ls": [f"{a}.s", "'k1'", "null", "'a, b'"], "ld": [f"{a}.d", "date '2021-01-01'"]}[k])
def alist(a, k, depth=0):
    """A list of the same kind as the column `k`."""
    if depth > 1 or R.random() < .35: return f"{a}.{k}"
    x = lambda: alist(a, k, depth + 1)
    n = lambda: R.choice(["1", "2", "-1", "-2", f"{a}.id % 4", "null", "0", "9"])
    return R.choice([lambda: f"({x()} || {x()})", lambda: f"list_append({x()}, {elem(a, k)})", lambda: f"list_prepend({elem(a, k)}, {x()})", lambda: f"list_concat({x()}, {x()})", lambda: f"list_reverse({x()})",
        lambda: f"list_sort({x()}{R.choice(['', ", 'desc'", ", 'asc', 'nulls first'", ", 'desc', 'nulls last'"])})", lambda: f"list_reverse_sort({x()})", lambda: f"{x()}[{n().replace('null', '1')}:{R.choice(['', n().replace('null', '3')])}]", lambda: f"list_sort(list_distinct({x()}))",
        lambda: f"[{elem(a, k)}, {elem(a, k)}, {a}.{k}[1]]", lambda: f"list_filter({x()}, lambda e: e {R.choice(['<', '>=', '<>'])} {elem(a, k)})", lambda: f"list_filter({x()}, lambda e, n: n % 2 = {a}.id % 2)", lambda: f"[e for e in {x()} if e is not null]",
        lambda: f"list_resize({x()}, {R.randint(0, 5)})", lambda: f"coalesce({x()}, {x()})", lambda: f"list_where({a}.{k}, list_transform({a}.{k}, lambda e: e is not null))", lambda: f"list_sort(list_intersect({x()}, {x()}))",
        lambda: f"case when {cond(a, 3)} then {x()} else {x()} end", lambda: f"list_transform({x()}, lambda e, n: {R.choice([f'coalesce(e, {elem(a, k)})', 'e', f'case when n > 1 then e end'])})"])()
def from_list(a):
    k = R.choice(list(KINDS))
    x = lambda: alist(a, k)
    some = [lambda: f"len({x()})", lambda: f"{x()}[{R.choice(['1', '2', '-1', a + '.id % 3', '0', '99'])}]", lambda: f"list_contains({x()}, {elem(a, k)})", lambda: f"list_position({x()}, {elem(a, k)})", lambda: f"{x()} {R.choice(['=', '<', '>', '<=', '>=', '<>', 'is distinct from'])} {x()}",
        lambda: f"list_has_any({x()}, {x()})", lambda: f"list_has_all({x()}, {x()})", lambda: f"list_unique({x()})", lambda: f"list_min({x()})", lambda: f"list_max({x()})", lambda: f"list_count({x()})", lambda: f"list_first({x()})", lambda: f"list_last({x()})",
        lambda: f"array_to_string({x()}, '-')" if k not in ("lf",) else f"len({x()})", lambda: f"{x()}::varchar", lambda: x(), lambda: x(), lambda: f"{elem(a, k)} = any({x()})", lambda: f"(select count(*) from unnest({x()}) u(e))", lambda: f"(select max(e) from unnest({a}.{k}) u(e) where e {R.choice(['<', '>'])} {elem(a, k)})"]
    if KINDS[k] in ("int", "float", "dec"): some += [lambda: f"list_sum({x()})", lambda: f"list_avg({x()})", lambda: f"list_median({x()})", lambda: f"list_reduce({a}.{k}, lambda p, q: p + q, {elem(a, k).replace('null', '1')})", lambda: f"list_transform({x()}, lambda e: e * 2 + {a}.id)"]
    if KINDS[k] == "text": some += [lambda: f"string_split({a}.s, '{R.choice(['1', 'k', ''])}')", lambda: f"list_transform({x()}, lambda e: upper(e) || {a}.id)", lambda: f"regexp_extract_all({a}.s, '[0-9]')", lambda: f"list_string_agg({x()})"]
    return R.choice(some)()
# Binary data, times, intervals, maps and time zones, in a zone where the clocks change.
if PART == "types":
    import os
    os.environ["TZ"] = "America/New_York"
    SETUP += """create table kinds as select id, i, j, f, s, d, b, m, r, case when id % 11 = 4 then null else encode(s || chr((id % 9 + 1)::int)) end bl, case when id % 7 = 1 then null else time '00:00:00' + to_microseconds((id * 7919 % 86400) * 1000000 + id % 3 * 250000) end c,
  case when id % 13 = 6 then null when id % 5 = 0 then timestamptz '2024-11-03 04:00:00+00' + to_minutes(id % 300) when id % 5 = 1 then timestamptz '2024-03-10 05:00:00+00' + to_minutes(id % 300) else timestamptz '2024-01-01 00:00:00+00' + to_seconds(id * 65537 % 31536000) end z,
  case when id % 9 = 2 then null else (to_months((id % 5)::int) + to_days((id % 29)::int) + to_microseconds((id * 7919 % 86400) * 1000000)) * (id % 2 * 2 - 1) end x, case when id % 10 = 3 then null else map_from_entries([{'k': k, 'v': case when k % 3 = 0 then null else s || k end} for k in range(id % 4)]) end mp,
  map([d, d + 1], [j, null]) md, timestamp '2024-03-09 12:00:00' + to_minutes((id * 37 % 3000)::int) t from mid;"""
UNITS = ["year", "month", "day", "hour", "minute", "second", "week", "quarter", "millisecond"]
def span(a): return R.choice([f"{a}.x", f"{a}.x", "interval '1 month'", "interval '-1 day 2 hours'", "interval '90 minutes'", f"to_days({a}.i::int)", f"to_hours({a}.j)", f"to_months({a}.i::int % 7)", f"({a}.t - {a}.d)", f"({a}.z - timestamptz '2024-06-01')", f"{a}.x * 2", f"-{a}.x"])
def zoned(a, depth=0):
    if depth > 1 or R.random() < .4: return f"{a}.z"
    x = lambda: zoned(a, depth + 1)
    return R.choice([lambda: f"({x()} {R.choice('+-')} {span(a)})", lambda: f"{a}.t::timestamptz", lambda: f"date_trunc('{R.choice(['year', 'month', 'day', 'week', 'minute'])}', {x()})", lambda: f"({a}.t at time zone '{R.choice(['Europe/Paris', 'Asia/Kolkata', 'UTC'])}')", lambda: f"coalesce({x()}, {x()})", lambda: f"to_timestamp({a}.id * 86400.5)", lambda: f"{a}.d::timestamptz", lambda: f"greatest({x()}, {x()})"])()
def clock(a): return R.choice([f"{a}.c", f"{a}.c", f"({a}.c + {span(a)})", f"{a}.t::time", f"({a}.c - interval '1 hour')", f"make_time({a}.id % 24, {a}.id % 60, {a}.id % 50 + 0.5)", f"least({a}.c, time '12:00')"])
def blob(a): return R.choice([f"{a}.bl", f"{a}.bl", f"({a}.bl || '\\xFF'::blob)", f"encode({a}.s)", f"unhex(hex({a}.bl))", f"from_base64(to_base64({a}.bl))", f"{a}.bl[1:2]", f"repeat({a}.bl, 2)"])
def amap(a): return R.choice([f"{a}.mp", f"{a}.mp", f"map([{a}.id % 5], [{a}.s])", f"map_concat({a}.mp, map([1::bigint, 9], [{a}.s, 'z']))", f"map_from_entries(map_entries({a}.mp))", "map([], [])::map(bigint, varchar)"])
def kind(a): return R.choice([span, zoned, clock, blob, amap])(a)
def from_kind(a):
    of = R.choice([span, zoned, clock, blob, amap]); x = lambda: of(a); op = R.choice(["=", "<", ">", "<=", ">=", "<>", "is distinct from", "is not distinct from"])
    own = {span: [lambda: f"extract({R.choice(UNITS + ['epoch'])} from {x()})", lambda: f"{x()} + {x()}", lambda: f"{a}.t + {x()}", lambda: f"{a}.d - {x()}", lambda: f"date_trunc('{R.choice(UNITS)}', {x()})", lambda: f"age({a}.t, {a}.d::timestamp)"],
        zoned: [lambda: f"extract({R.choice(UNITS + ['epoch', 'timezone', 'timezone_hour', 'dow', 'doy'])} from {x()})", lambda: f"{x()} - {x()}", lambda: f"{x()}::{R.choice(['timestamp', 'date', 'varchar'])}", lambda: f"{x()} at time zone '{R.choice(['Asia/Tokyo', 'Europe/London'])}'", lambda: f"strftime({x()}, '%Y-%m-%d %H:%M:%S %z')", lambda: f"date_diff('{R.choice(['day', 'month', 'second', 'week'])}', {a}.z, {x()})", lambda: f"{x()} {op} {a}.t", lambda: f"epoch_ms({x()})", lambda: f"age({x()}, {a}.z)"],
        clock: [lambda: f"extract({R.choice(['hour', 'minute', 'second', 'epoch', 'millisecond'])} from {x()})", lambda: f"{a}.d + {x()}", lambda: f"strftime({a}.d + {x()}, '%H-%M')", lambda: f"date_diff('minute', {a}.c, {x()})"],
        blob: [lambda: f"hex({x()})", lambda: f"octet_length({x()})", lambda: f"md5({x()})", lambda: f"to_base64({x()})", lambda: f"decode({a}.bl)"],
        amap: [lambda: f"{x()}[{R.choice(['0', '1', '2', a + '.i'])}]", lambda: f"map_keys({x()})", lambda: f"map_values({x()})", lambda: f"cardinality({x()})", lambda: f"map_extract({x()}, 1)", lambda: f"map_contains({x()}, {R.randint(0, 3)})", lambda: f"{a}.md[{a}.d]", lambda: f"map_entries({x()})", lambda: f"to_json({x()})"]}[of]
    return R.choice(own * 2 + [x, lambda: f"{x()}::varchar", lambda: f"{x()} {op} {x()}", lambda: f"case when {cond(a, 3)} then {x()} else {x()} end", lambda: f"[{x()}, {x()}]", lambda: f"{{'k': {x()}, 'l': {a}.i}}", lambda: f"{x()} in ({x()}, {x()})"])()
def types():
    t, k = "kinds a", R.random()
    c = lambda: "a." + R.choice(["bl", "c", "z", "x", "mp", "md"])
    where = R.choice(["", f" where {cond('a', 2)}", f" where a.z {R.choice(['<', '>='])} timestamptz '2024-0{R.randint(1, 9)}-10'", " where a.id < 400", f" where a.x {R.choice(['<', '>'])} {R.choice(['a.t - a.d', 'interval 3 days'])}", f" where {zoned('a')} {R.choice(['<', '>'])} {zoned('a')}"])
    if k < .55: return f"select a.id, {from_kind('a')} x, {from_kind('a')} y from {t}{where}"
    if k < .67: return f"select {R.choice([c(), c(), 'date_trunc(chr(100) || chr(97) || chr(121), a.z)', 'a.z::date', 'a.b'])} g, count(*), min({c()}), max({c()}), count(distinct {c()}), first(a.bl order by a.id) from {t}{where} group by 1"
    if k < .73: return f"select a.b, min({R.choice(['a.x', 'a.t - a.d', '-a.x'])}), median(a.{R.choice('zc')}), avg(a.{R.choice('zc')}), arg_max(a.mp, a.id), max(a.x) from {t}{where} group by 1"
    if k < .82: return f"select a.id from {t}{where} order by {c()}{R.choice(['', ' desc'])}{R.choice(['', ' nulls first'])}, {c()}, a.id -- ordered"
    if k < .88: x = R.choice(["bl", "c", "z", "x", "mp"]); return f"select count(*), sum(a.id) from {t} {R.choice(['join', 'left join', 'semi join', 'full join'])} (select * from kinds where id < 900) c on a.{x} = c.{x}"
    if k < .93: return f"select a.id, lag({c()}) over (order by a.id) v, max({c()}) over (partition by a.b order by a.id rows between {R.randint(0, 5)} preceding and current row) w, count(*) over (order by a.t range between interval {R.randint(1, 9)} hours preceding and current row) n from {t} where a.id < 700"
    if k < .96: return f"select a.b g, list({c()} order by a.id) from {t}{where} group by 1"
    x = R.choice(["bl", "c", "z", "x", "mp"])
    return f"select {R.choice(['distinct ', ''])}a.{x} from {t}{where} {R.choice(['union', 'except', 'intersect', 'union all'])} select a.{x} from kinds a where a.id % 3 = 0"
def lists():
    t, k, c = "deep a", R.random(), lambda: "a." + R.choice(list(KINDS))
    where = R.choice(["", f" where {cond('a', 2)}", f" where len({c()}) > {R.randint(0, 3)}", " where a.id < 400"])
    if k < .4: return f"select a.id, {from_list('a')} x, {from_list('a')} y from {t}{where}"
    if k < .5: g = c(); return f"select {g}, count(*), min({c()}), max({c()}), count(distinct {c()}) from {t}{where} group by 1"
    if k < .58: return f"select a.id from {t}{where} order by {c()}{R.choice(['', ' desc'])}{R.choice(['', ' nulls first'])}, {c()}, a.id -- ordered"
    if k < .72:
        x = R.choice(list(KINDS)); y = R.choice(list(KINDS))
        return R.choice([lambda: f"select a.id, unnest({alist('a', x)}) x, unnest({alist('a', y)}) y from {t}{where}", lambda: f"select e, count(*), sum(a.j) from {t}, unnest({alist('a', x)}) u(e){where} group by e",
            lambda: f"select a.id, e, n from {t} {R.choice(['cross join', 'left join'])} unnest(a.{x}) with ordinality u(e, n)".replace("ordinality u(e, n)", "ordinality u(e, n) on true" if R.random() < 2 else "").replace("cross join", "join"), lambda: f"select unnest(a.{x}) e, count(*) from {t}{where} group by e",
            lambda: f"select a.id, e from {t} left join unnest(a.{x}) u(e) on e {R.choice(['<', '>'])} {elem('a', x)}"])()
    if k < .8: return f"select a.{R.choice(['b', 's', 'i'])} g, list({R.choice([elem('a', 'li'), 'a.s', 'a.f', 'a.li', 'a.m'])} order by {R.choice(['', 'a.j desc, '])}a.id){R.choice(['', f' filter (where {cond(chr(97), 3)})'])} l, md5(array_agg(a.id order by a.id)::varchar) from {t}{where} group by 1"
    if k < .86: x = R.choice(list(KINDS)); return f"select count(*), sum(a.id), max(c.id) from {t} {R.choice(['join', 'left join', 'semi join', 'full join'])} (select * from deep where id < 900) c on a.{x} = c.{x}".replace(", max(c.id)", "" if R.random() < 2 else "")
    if k < .92: return f"select a.id, list({R.choice(['a.i', 'a.s', 'a.m'])}) over (partition by a.b order by a.id rows between {R.randint(0, 5)} preceding and {R.choice(['current row', '2 following'])}) w, lag({c()}) over (order by a.id) v from {t} where a.id < 700"
    if k < .96: return f"select a.ll, a.ll[{R.choice(['1', '-1', '2'])}], flatten(a.ll), len(a.ll), list_sort(a.ll), a.ll::varchar, unnest(a.ll) from deeper a where a.id < 500"
    return f"select {R.choice(['distinct ', ''])}{c()} from {t}{where} {R.choice(['union', 'except', 'intersect'])} select {c()} from deep a where a.id % 3 = 0".replace(chr(0), "")
RECS = {"p": ["n", "t", "d"], "q": ["x", "y", "in"], "w": ["l", '"S p"']}
def arec(a, k, depth=0):
    """A struct of the same kind as the column `k`."""
    if depth > 1 or R.random() < .4: return f"{a}.{k}"
    x = lambda: arec(a, k, depth + 1)
    same = [lambda: f"coalesce({x()}, {x()})", lambda: f"case when {cond(a, 3)} then {x()} else {x()} end", lambda: f"(select max({k}) from recs c where c.id = {a}.id)"]
    if k == "p": same += [lambda: f"{{'n': {R.choice(['i', 'j', 'id', '3'])}, 't': {text(a)}, 'd': {a}.d}}", lambda: f"struct_update({x()}, n := {a}.{R.choice(INTS)})", lambda: f"struct_update({x()}, t := {text(a)})", lambda: f"struct_pack(d := null, t := {a}.s, n := {a}.id % 4)",
        lambda: f"{x()}::varchar::struct(n bigint, t varchar, d date)", lambda: f"list_max([{x()}, {x()}])", lambda: f"[{x()}, {x()}][{R.choice(['1', '2', '-1'])}]"]
    if k == "q": same += [lambda: f"{{'x': {a}.m, 'y': {a}.f, 'in': {{'a': {a}.i % 5, 'b': {a}.s}}}}", lambda: f"struct_update({x()}, y := {R.choice(['0.5::double', a + '.f'])})"]
    return R.choice(same)()
def from_rec(a):
    k = R.choice(list(RECS)); g = R.choice(RECS[k]); x = lambda: arec(a, k)
    some = [lambda: f"({x()}).{g}", lambda: f"{a}.{k}.{g}", lambda: f"{x()}['{g.strip(chr(34))}']", x, lambda: f"{x()}::varchar", lambda: f"{x()} {R.choice(['=', '<', '>', '<=', '>=', '<>', 'is distinct from', 'is not distinct from'])} {x()}", lambda: f"{x()} is null", lambda: f"struct_extract({x()}, '{g.strip(chr(34))}')",
        lambda: f"struct_insert({x()}, new := {a}.{R.choice('ijmr')})", lambda: f"{x()} in ({x()}, {x()})", lambda: f"list_contains([{x()}, {x()}], {x()})", lambda: f"{{'k': {x()}, 'o': {a}.{R.choice('ijs')}}}", lambda: f"list_sort([{x()}, {x()}, {x()}]{R.choice(['', ", 'desc'", ", 'asc', 'nulls first'"])})",
        lambda: f"greatest({x()}, {x()})", lambda: f"({x()} = {x()}) is null", lambda: f"({a}.i, {a}.s) {R.choice(['<', '=', '>=', '<>'])} ({R.choice(['3', 'null', a + '.j'])}, {R.choice(['chr(107)', a + '.s'])})",
        lambda: f"list_transform({a}.l, lambda e: e.{R.choice('kv')})", lambda: f"list_filter({a}.l, lambda e: e.k {R.choice(['<', '>', 'is distinct from'])} {a}.j)", lambda: f"{a}.l[{R.choice(['1', '2', '-1'])}].{R.choice('kv')}", lambda: f"[{{'e': e, 'm': {a}.m}} for e in {a}.w.l]", lambda: f"list_sort({a}.l)", lambda: f"{a}.q.in.{R.choice('ab')}",
        lambda: f"len({a}.w.l)", lambda: f"{a}.u[1]", lambda: f"({a}.i, {a}.s) {R.choice(['in', 'not in'])} ((3, 'k3'), (1, null))", lambda: f"({a}.id, {a}.b) {R.choice(['in', 'not in'])} (select c.id, c.b from small c where c.i {R.choice(['> 1', 'is not null', '< 0'])})"]
    return R.choice(some)()
def structs():
    t, k = "recs a", R.random()
    c = lambda: "a." + R.choice(["p", "q", "w", "u", "l", "q.in"])
    where = R.choice(["", f" where {cond('a', 2)}", f" where a.p.n {R.choice(['<', '>', '='])} {R.choice(['a.i', 'a.j', '5', 'a.q.in.a'])}", " where a.id < 400", f" where {arec('a', 'p')} {R.choice(['<', '>', '=', '<>'])} {arec('a', 'p')}", f" where (a.i, a.s) {R.choice(['in', 'not in'])} (select c.i, c.s from small c where c.i is not null{R.choice(['', ' and c.s is not null'])})"])
    if k < .5: return f"select a.id, {from_rec('a')} x, {from_rec('a')} y from {t}{where}"
    if k < .6: g = R.choice([c(), "a.p.n", "a.q.in", "(a.b, a.s)"]); return f"select {g}, count(*), min({c()}), max({c()}), count(distinct {c()}), first(a.p.t order by a.id) from {t}{where} group by 1"
    if k < .7: return f"select a.id from {t}{where} order by {c()}{R.choice(['', ' desc'])}{R.choice(['', ' nulls first'])}, {c()}, a.id -- ordered"
    if k < .8: return f"select a.id, {R.choice(['unnest(a.l) z', 'unnest(a.p)', 'unnest(a.l, recursive := true)', 'unnest(a.q, recursive := true)', 'a.p.*', 'unnest(a.q)', 'unnest([a.p, a.p], recursive := true)', 'unnest(a.w)'])} from {t}{where}"
    if k < .86: x = R.choice(["p", "q", "w", "u", "l"]); return f"select count(*), sum(a.id) from {t} {R.choice(['join', 'left join', 'semi join', 'full join'])} (select * from recs where id < 900) c on {R.choice([f'a.{x} = c.{x}', '(a.i, a.s) = (c.i, c.s)', 'a.p.n = c.q.in.a and a.p.t = c.p.t'])}"
    if k < .91: return f"select a.id, lag({c()}) over (order by a.id) v, max(a.p) over (partition by a.b order by a.id rows between {R.randint(0, 5)} preceding and current row) w from {t} where a.id < 700"
    if k < .95: return f"select a.b g, list(a.{R.choice(['p', 'q.in', 'u'])} order by a.id), arg_max(a.p, a.id), max(a.p).n from {t}{where} group by 1"
    x = R.choice(["p", "q", "w", "u", "l"])
    return f"select {R.choice(['distinct ', ''])}a.{x} from {t}{where} {R.choice(['union', 'except', 'intersect', 'union all'])} select a.{x} from recs a where a.id % 3 = 0"
PATHS = {"o": ["n", "t", "d", "o", "$.o.a", "$.o.l", "$.o.l[0]", "$.o.l[-1]", "/o/m", "$.o.l[*]", "$.*", "nope", "$.o.nope[3]", "$..a"], "x": ["k", "v", "$[0]", "$[1]", "$", "$[*]"], "t": ["id", '$."q\\"r"[0]', '$."q\\"r"[1].z', "e", "/e/f", "$.e.*"]}
def adoc(a, depth=0):
    """A JSON value."""
    k = R.choice(["o", "x", "o", "x", "t"]); x = lambda: adoc(a, depth + 1)
    if depth > 1 or R.random() < .4: return f"{a}.{k}" + ("::json" if k == "t" else "")
    return R.choice([lambda: f"({a}.{k}->'{R.choice([p for p in PATHS[k] if '*' not in p and '..' not in p])}')", lambda: f"to_json({a}.{R.choice(['i', 's', 'f', 'm', 'd', 'b', 'l'])})", lambda: f"case when {cond(a, 3)} then {x()} else {x()} end", lambda: f"coalesce({x()}, {x()})",
        lambda: f"json_merge_patch({a}.{R.choice(['o', 't'])}, json_object('n', {a}.j, 'new', {x()}))", lambda: f"json_object('a', {x()}, 'b', {a}.{R.choice('ijsmf')})", lambda: f"json_array({x()}, {a}.{R.choice('ijsmf')})", lambda: f"{a}.l[{R.choice(['1', '2', '-1'])}]"])()
def from_doc(a):
    x = lambda: adoc(a); k = R.choice(["o", "o", "x", "t"]); p = R.choice(PATHS[k])
    return R.choice([lambda: f"({a}.{k}->>'{p}')", lambda: f"({a}.{k}->'{p}')", x, lambda: f"json_type({x()})", lambda: f"json_array_length({x()})", lambda: f"json_keys({x()})", lambda: f"{x()}::varchar", lambda: f"try_cast({x()} as {R.choice(['int', 'double', 'varchar[]', 'json[]', 'boolean'])})", lambda: f"json_contains({x()}, {x()})",
        lambda: f"{x()} {R.choice(['=', '<', '>', '<>', 'is distinct from'])} {x()}", lambda: f"json_exists({a}.{k}, '{[q for q in PATHS[k] if '*' not in q and '..' not in q][0]}')", lambda: f"json_pretty({x()})", lambda: f"({a}.o->>'n')::bigint + {a}.j", lambda: f"json_valid({a}.{R.choice(['s', 't'])})", lambda: f"list_sort({a}.l)", lambda: f"{{'k': {x()}}}",
        lambda: f"json_extract_string({a}.o, ['n', '$.o.a'])", lambda: f"from_json({a}.o, '{{\"n\":\"BIGINT\",\"o\":{{\"l\":[\"DOUBLE\"],\"m\":\"DECIMAL(12,2)\"}}}}')", lambda: f"length({x()})", lambda: f"{a}.o.o.a", lambda: f"{a}.x[0]"])()
def docs():
    t, k = "docs a", R.random()
    c = lambda: R.choice(["a.o", "a.x", "a.l", "(a.o->'t')", "(a.o->>'n')", "(a.o->'$.o.a')"])
    where = R.choice(["", f" where {cond('a', 2)}", f" where (a.o->>'n')::int {R.choice(['<', '>', '='])} {R.choice(['a.j', '5'])}", " where a.id < 400", f" where a.x::varchar like '%{R.choice(['k', '1', 'true'])}%'"])
    if k < .55: return f"select a.id, {from_doc('a')} x, {from_doc('a')} y from {t}{where}"
    if k < .68: return f"select {c()} g, count(*), min({c()}), max({c()}), count(distinct {c()}), first(a.o->>'t' order by a.id) from {t}{where} group by 1"
    if k < .78: return f"select a.id from {t}{where} order by {c()}{R.choice(['', ' desc'])}{R.choice(['', ' nulls first'])}, {c()}, a.id -- ordered"
    if k < .86: x = R.choice(["(a.{}->>'t') = (c.{}->>'t')", "a.x = c.x", "(a.{}->'n') = (c.{}->'$.o.l[2]')", "a.l = c.l"]).replace("{}", "o"); return f"select count(*), sum(a.id) from {t} {R.choice(['join', 'left join', 'semi join', 'full join'])} (select * from docs where id < 900) c on {x}"
    if k < .92: return f"select a.b g, list({R.choice(['a.x', 'a.o'])} order by a.id) from {t}{where} group by 1"
    if k < .96: return f"select a.id, unnest(a.l) u from {t}{where}"
    x = R.choice(["x", "o", "l"])
    return f"select {R.choice(['distinct ', ''])}a.{x} from {t}{where} {R.choice(['union', 'except', 'intersect', 'union all'])} select a.{x} from docs a where a.id % 3 = 0"
def query():
    if PART == "json": return docs()
    if PART == "types": return types()
    if PART == "structs": return structs()
    if PART == "lists": return lists()
    if PART == "sorts": return sort()
    if PART == "wider": return wider()
    if not WINDOWS and R.random() < .08: return shared()
    t = R.choice(["small", "mid", "mid", "wide"])
    src, a = f"{t} a", "a"
    joined = R.random() < .45 and not WINDOWS
    if joined:
        u = R.choice(["small", "small", "mid"])
        on = R.choice(["a.i = c.i", "a.id = c.id", "a.s = c.s" if t == "small" else "a.id = c.i", "a.id = c.j and a.b = c.b", "a.i = c.id", "a.i = c.m", "a.m = c.m"])
        if R.random() < .3: on += f" and {cond('c', 2)}" if R.random() < .5 else (" and a.j < c.j")
        src += f" {R.choice(['join', 'left join', 'right join', 'full join'])} {u} c on {on}"
    pickc = lambda: R.choice(["a", "c"]) if joined else "a"
    where = f" where {cond(pickc())}" if R.random() < .6 else ""
    k = 1 if WINDOWS else R.random()
    if k < .3:
        return f"select {', '.join(agg(pickc()) for _ in range(3))} from {src}{where}"
    if k < .7:
        keys = [R.choice([lambda: f"{pickc()}.{R.choice(['i', 's', 'b', 'd', 'r'])}", lambda: f"{pickc()}.j % 7", lambda: text(pickc())])() for _ in range(R.choice([1, 1, 2]))]
        having = f" having count(*) > {R.randint(1, 4)}" if R.random() < .3 else ""
        return f"select {', '.join(keys)}, {agg(pickc())}, {agg(pickc())} from {src}{where} group by {', '.join(str(i + 1) for i in range(len(keys)))}{having}"
    if (k < .85 or WINDOWS) and not joined:
        w = [window("a") for _ in range(R.choice([1, 1, 2, 3]))]
        if R.random() < .2: return f"select a.id, a.s from {src}{where} qualify {w[0]} {R.choice(['<', '>=', '<>'])} {R.choice(['3', '10', '0'])}" if not re.search(r"^(min|max|first_value|last_value|lead)\(", w[0]) else f"select a.id from {src}{where} qualify {w[0]} is null"
        rows = "" if R.random() < .3 else "order by q.id limit 300"
        return f"select * from (select a.id, {', '.join(f'{x} w{i}' for i, x in enumerate(w))} from {src}{where}) q {rows}"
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
        if "blood trap" in ea: print(f"FAIL {SEED}/{i}: crashed: {ea[:300]}\n     {q}", flush=True); return "bad"
        if ca and cb: return "both"
        if "Not implemented" in ea or "add an explicit CAST" in ea: return "refused"
        if ca or cb: print(f"FAIL {SEED}/{i}: {'ours: ' + ea if ca else 'only DuckDB fails: ' + eb.splitlines()[0]}\n     {q}", flush=True); return "bad"
        d = cmp.differ(cmp.rows(a), cmp.rows(b), q.endswith("-- ordered"))
        if d: print(f"FAIL {SEED}/{i}: {d}\n     {q}", flush=True); return "bad"
        return "ok"
    with ThreadPoolExecutor(5) as pool: res = list(pool.map(one, enumerate(queries)))
print(f"{res.count('ok')} match, {res.count('refused')} not supported, {res.count('both')} fail in both, {res.count('bad')} differ")
sys.exit(res.count("bad") > 0)
