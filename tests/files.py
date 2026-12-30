#!/usr/bin/env python3
"""Reads many files as one table and compares the answers, and what is refused, with DuckDB.

files.py [COUNT] [SEED]     fixed cases, then COUNT random sets of files (default 60)
"""
import os, pathlib, random, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
ARGS = [int(x) for x in sys.argv[1:]]
sys.argv = [sys.argv[0], "none"]
import importlib.util
spec = importlib.util.spec_from_file_location("compare", pathlib.Path(__file__).with_name("compare.py"))
cmp = importlib.util.module_from_spec(spec); spec.loader.exec_module(cmp)
MEMORY = ["-memory", os.environ["MEMORY"]] if os.environ.get("MEMORY") else []

def run(cmd, q, cwd):
    p = subprocess.run([*cmd, "-c", q], capture_output=True, text=True, timeout=120, cwd=cwd)
    return p.returncode, p.stdout, p.stderr

def check(q, cwd):
    """None when both give the same rows, or both refuse."""
    a, b = run([cmp.DUCK, *MEMORY, "-csv"], q, cwd), run(["duckdb", "-no-agent", "-csv", "-nullvalue", ""], q, cwd)
    if a[0] not in (0, 1): return f"crashed with {a[0]}: {a[2][:200]}"
    if a[0] and b[0]: return None
    if a[0] or b[0]: return f"only {'DuckDB' if a[0] else 'BloodyDuck'} can do it: {(a[2] or b[2])[:200]}"
    if a[1].splitlines()[:1] != b[1].splitlines()[:1]: return f"columns {a[1].splitlines()[:1]}, DuckDB {b[1].splitlines()[:1]}"
    return cmp.differ(cmp.rows(a[1]), cmp.rows(b[1]), "order by" in q, False)

TREE = {  # path: a query for Parquet, or the text of a CSV file
    "d/a/1.parquet": "select range i, 'a' s, range * 1.5::double f from range(3)", "d/a/2.parquet": "select range + 10 i, 'b' s, range * 2.5::double f from range(3)",
    "d/b/3.parquet": "select 'c' s, range::int i from range(2)", "d/b/c/4.parquet": "select range i, 9 extra from range(2)", "d/b/5.parquet": "select 'txt' i, 'e' s, 0.5::double f",
    "h/year=2023/region=eu/x.parquet": "select 1 v", "h/year=2024/region=us/y.parquet": "select 2 v union all select 3", "h/year=2024/region=x%20y/z.parquet": "select 4 v",
    "n/p=1/a.parquet": "select 1 v", "n/p=__HIVE_DEFAULT_PARTITION__/a.parquet": "select 3 v", "k/when=2024-01-02/a.parquet": "select 1 v", "k/when=2024-01-03/a.parquet": "select 2 v",
    "z/m=01/k=9.parquet": "select 1 v, 2 x", "z/m=12/k=9.parquet": "select 1 v, 3 x", "mix/a=1/a.parquet": "select 1 v", "mix/b=2/a.parquet": "select 2 v", "own/s=9/a.parquet": "select 's' s, 1 v",
    "eq/p=a=b/a.parquet": "select 1 v", "neg/u=-5/a.parquet": "select 1 v", "neg/u=+5/a.parquet": "select 2 v", "ord/.dot.parquet": "select 1 v", "ord/b.parquet": "select 2 v", "ord/b-1.parquet": "select 4 v",
    "ord/b10.parquet": "select 5 v", "ord/b9.parquet": "select 6 v", "fn.parquet": "select 'x' filename, 1 v", "none.parquet": "select 1 v, 'q' s where false", "x-y/x.parquet": "select 1 v", "x/x.parquet": "select 2 v",
    "lit/q[1].parquet": "select 3 v", "lit/q1.parquet": "select 4 v", "lit/r[1].parquet": "select 5 v", "case1.parquet": "select 1 A, 2::decimal(9,2) d", "case2.parquet": "select 2.7::double a, 2.345::decimal(9,3) d",
    "case3.parquet": "select date '2024-01-01' a, 1::decimal(5,1) d", "t/bool.parquet": "select true a", "t/int.parquet": "select 5 a", "t/str.parquet": "select 'hi' a", "t/date.parquet": "select date '2024-01-01' a",
    "t/ts.parquet": "select timestamp '2024-01-01 10:00:00' a", "t/dec.parquet": "select 1.5::decimal(5,2) a", "t/dbl.parquet": "select 1.5::double a", "t/big.parquet": "select 5::bigint a",
    "csv/n1.csv": "a,b\n1,2\n", "csv/n2.csv": "b,a\n7,8\n", "csv/n3.csv": "a;b\n5;6\n", "csv/t1.csv": "a,b\nx,y\n", "csv/t2.csv": "a,b\nz,w\n", "csv/h.csv": "a,b\n", "csv/empty.csv": "", "csv/m1.csv": "1,2\n3,4\n", "csv/m2.csv": "5,6\n",
    "csv/m3.csv": "5\n", "csv/quoted.csv": 'b,a\n"x ""y"", z",\n"line\nbreak",3\n', "c1/i.csv": "a\n1\n2\n", "c1/f.csv": "a\n1.5\n", "c1/s.csv": "a\nzz\n", "c1/b.csv": "a\ntrue\n", "cy/y=1/a.csv": "a,b\n1,q\n", "cy/y=2/a.csv": "a,b\n2,w\n"}
CASES = """from 'd/a/*.parquet'
from 'd/**/*.parquet'
from read_parquet('d/**/*.parquet', union_by_name=true)
from read_parquet(['d/b/3.parquet','d/a/*.parquet'])
from read_parquet(['d/a/1.parquet','d/a/1.parquet'])
from read_parquet(['d/a/*.parquet','d/b/5.parquet'])
select filename, i from read_parquet(['d/b/3.parquet','d/b/5.parquet'], union_by_name=true) where i < 'u'
from 'h/*/*/*.parquet'
from read_parquet('h/*/*/*.parquet', hive_partitioning=false)
from read_parquet('h/**/*.parquet', union_by_name=true, filename=true)
select year, region, sum(v) s from 'h/**/*.parquet' where year >= 2024 and region <> 'eu' group by all order by year, region
select v from 'h/**/*.parquet' where region like 'x%' or year = 2023
select h.v, n.v w from 'h/**/*.parquet' h join 'n/*/*.parquet' n on h.year - 2022 = n.p
from 'n/*/*.parquet' where p is null
select typeof(\"when\") t, \"when\" + 1 n from 'k/*/*.parquet'
from 'z/m=*/*.parquet' where m > '05'
from 'z/m=*/*.parquet' where m = 1
from 'z/m=*/*.parquet' where m in (2, 12)
select m from 'z/m=*/*.parquet' where 12 <> m or m is null
select z.v from 'z/m=*/*.parquet' z join range(5) r(n) on z.m = r.n
from 'z/m=*/*.parquet' where m < 5
select case m when 1 then 'jan' else 'dec' end c from 'z/m=*/*.parquet'
from 'z/m=01/*.parquet'
select r.n, h.v, h.year from range(5) r(n) left join 'h/**/*.parquet' h on h.v = r.n where h.year is null or h.year = 2023
select r.n, h.v from range(5) r(n) left join 'h/**/*.parquet' h on h.v = r.n and h.year = 2024
select h.v, r.n from 'h/**/*.parquet' h left join range(3) r(n) on h.v = r.n and h.year = 2024
select h.v, r.n from 'h/**/*.parquet' h left join range(3) r(n) on h.v = r.n where h.year = 2024
select h.v, r.n from 'h/**/*.parquet' h right join range(6) r(n) on h.v = r.n where year is null
select h.v, r.n from 'h/**/*.parquet' h right join range(6) r(n) on h.v = r.n and year = 2024
select h.v, r.n from 'h/**/*.parquet' h full join range(6) r(n) on h.v = r.n and h.year = 2024
select h.v, r.n from 'h/**/*.parquet' h full join range(6) r(n) on h.v = r.n where h.year = 2024
select a.v, b.v w from 'h/**/*.parquet' a, 'h/**/*.parquet' b where a.year = 2023 and b.year = 2024
select a.v, b.v w from 'h/**/*.parquet' a join 'h/**/*.parquet' b on a.year < b.year and b.region = 'us'
select n from range(5) where n not in (select v from 'h/**/*.parquet' where year = 2024)
select n, (select max(v) from 'h/**/*.parquet' h where h.year = 2020 + r.n) m from range(6) r(n)
select n from range(6) r(n) where exists (select 1 from 'h/**/*.parquet' h where h.v = r.n and h.year = 2024)
with x as (select * from 'h/**/*.parquet' where year = 2024) select a.v from x a join x b using (v)
select v from 'h/**/*.parquet' where year = 2023 union all select v from 'h/**/*.parquet' where region = 'us'
select year, region from 'h/**/*.parquet' where year = 1900
select count(*) c, sum(v) s from 'h/**/*.parquet' where year = 1900
select v from 'h/**/*.parquet' where year in (2023, 2025) or region is null
select v from 'h/**/*.parquet' where not (year = 2023) and length(region) = 3
select v from 'h/**/*.parquet' where year between 2024 and 2030 and v > 2
select v from 'h/**/*.parquet' where filename like '%region=u%'
select h.v from 'h/**/*.parquet' h where h.filename = 'h/year=2023/region=eu/x.parquet' and year > 2000
select v from read_parquet('h/**/*.parquet', filename='src') where src not like '%2024%'
select * from 'h/**/*.parquet' t(a, year, b) where year = 2023
select year from 'h/**/*.parquet' h, range(2024, 2026) r(year) where h.year = 2024
select v as year from 'h/**/*.parquet' where year = 2024
from 'h/**/*.parquet' semi join 'k/*/*.parquet' k on v = k.v where year = 2023
from 'own/*/a.parquet' where s = 9
from 'own/*/a.parquet' where s = 8
from read_parquet(['ord/b.parquet','x/x.parquet','fn.parquet']) where filename = 'fn.parquet'
from read_parquet(['fn.parquet','z/m=12/k=9.parquet'], hive_partitioning=false) where filename = 'x'
from read_parquet(['ord/b.parquet','d/a/1.parquet']) where filename like 'ord%'
select v, p from 'n/*/*.parquet' where p is null
select v, p from 'n/*/*.parquet' where p is not null
select v from 'k/*/*.parquet' where "when" >= date '2024-01-03'
from 'two/*/*/x.parquet' t(v, b, a) where b = 1
from 'two/*/*/x.parquet' where b = 1
from 'mix/*/a.parquet'
from read_parquet('mix/*/a.parquet', hive_partitioning=true)
from 'own/*/a.parquet'
from 'eq/*/a.parquet'
from 'neg/*/a.parquet'
from glob('ord/*')
from glob('**')
from glob('d/**')
from glob('ord/[!b]*.parquet')
from glob('ord/b[0-9]*')
from glob('ord/b?.parquet')
from glob('./ord/b.parquet')
from glob('ord//b.parquet')
from glob('x*/x.parquet')
from glob('lit/q[1].parquet')
from glob('lit/r[1].parquet')
from 'lit/r[1].parquet'
from glob('link/*')
from glob('**/1.parquet')
from glob('ord')
from glob('ord/*/')
from glob('nothing')
from glob(['ord/b.parquet','x/*'])
from 'nothing/*.parquet'
from 'fn.parquet'
select filename from 'fn.parquet'
from read_parquet('fn.parquet', filename=true)
from read_parquet('fn.parquet', filename='src')
from read_parquet('z/m=*/*.parquet', filename='x')
from read_parquet('z/m=*/*.parquet', filename='m')
from read_parquet(['none.parquet','own/s=9/a.parquet'])
from read_parquet(['case1.parquet','case2.parquet'])
from read_parquet(['case2.parquet','case1.parquet'])
from read_parquet(['case1.parquet','case2.parquet'], union_by_name=true)
from read_parquet(['case1.parquet','case3.parquet'])
select count(filename) c from 'case1.parquet'
select a.filename from 'case1.parquet' a join 'case2.parquet' b on a.filename <> b.filename
select filename from 'case1.parquet' a, 'case2.parquet' b
select * from (select filename, * from 'case1.parquet')
select x.filename from (from 'case1.parquet') x
select * from 'z/*/*.parquet' natural join 'x/x.parquet'
select t.* from 'z/m=01/*.parquet' t(a, b, c)
select filename, count(*) n, sum(v) s from 'ord/*.parquet' group by filename order by filename
select filename from 'ord/*.parquet' order by v desc limit 2
select count(*) c from 'ord/*.parquet'
select v, (select count(*) from 'h/**/*.parquet' h where h.v = o.v) c from 'ord/*.parquet' o
create table t(a int, b varchar); copy t from 'cy/*/a.csv'; from t
create table t(v int); copy t from 'ord/*.parquet'; from t
create table t(v int, x int); copy t from 'z/**/*.parquet'; from t
create table t(b varchar, a int); copy t from 'cy/*/a.csv'; from t
create table t as from 'd/a/*.parquet'; insert into t from 'd/a/2.parquet'; select sum(i) s, count(*) c from t
from read_parquet('ord/b.parquet', nonsense=true)
from read_parquet(['ord/b.parquet', 'ord/none.parquet'])
from read_parquet(['ord/b.parquet', null])
from read_parquet([])
from read_parquet(['ord/b.parquet'], ['ord/b.parquet'])
from read_parquet(['ord/' || 'b.parquet'])
from read_parquet(union_by_name=true, 'ord/b.parquet')
from read_parquet('ord/b.parquet', union_by_name=true, union_by_name=false)
from read_parquet('ord/b.parquet', UNION_BY_NAME='yes')
from range(3, x=1)
from range([3])
from 'cy/*/a.csv'
select filename, y, a from 'cy/*/a.csv' where y = 2
from read_csv(['csv/t1.csv','csv/t2.csv'])
from read_csv(['csv/n1.csv','csv/n2.csv'])
from read_csv(['csv/n1.csv','csv/h.csv','csv/empty.csv'])
from read_csv(['csv/h.csv','csv/n1.csv'])
from read_csv(['csv/n1.csv','csv/n3.csv'])
from read_csv(['csv/m1.csv','csv/m2.csv'])
from read_csv(['csv/m1.csv','csv/m3.csv'])
from read_csv(['csv/m3.csv','csv/m1.csv'])
from read_csv(['csv/m1.csv','csv/m3.csv'], union_by_name=true, filename='src')
from read_csv(['csv/n1.csv','csv/t1.csv'])
from read_csv(['csv/n1.csv','csv/m1.csv'])
from read_csv(['csv/t1.csv','csv/quoted.csv'])
from read_csv('csv/n*.csv', header=false)
from read_csv('csv/n1.csv', header := true, delim => ',')
from read_csv(['c1/i.csv','c1/b.csv'])
from read_csv(['c1/f.csv','c1/i.csv'])
from read_csv('c1/*.csv', filename=true)""".split("\n")
# Answered here and refused by DuckDB: a header without any text below it, and a real column called filename.
OURS = [("from read_csv(['csv/x1.csv','csv/x2.csv'])", "id,2024\n1,x\n2,y\n"), ("select filename from 'fn.parquet', 'x/x.parquet'", "filename\nx\n"),
  ("select filename from 'fn.parquet', read_parquet(['x/x.parquet','x-y/x.parquet']) where filename = 'x'", "filename\nx\nx\n")]
# CSV files that a folder rules out are only read at the start: the end of this one is broken. Their types still count.
TREE |= {"cs/y=1/a.csv": "a,b\n1,2\n", "cs/y=2/a.csv": "a,b\n" + "x,3\n" * 100000 + "1\n1,2,3\n", "cs/y=3/a.csv": "a,b\n5,2.5\n"}
CASES += ["select typeof(a) t, * from 'cs/*/*.csv' where y = 1", "select typeof(b) t, * from 'cs/*/*.csv' where y <> 2 and b > 1", "select a from 'cs/*/*.csv' where y = 2",
  "select x.a, z.b from 'cs/*/*.csv' x join 'cs/*/*.csv' z on x.y = z.y - 2 and x.y < 2 where z.y = 3", "select count(*) c from 'cs/*/*.csv' where y = 7"]
TREE |= {"cf/y=1/a.csv": "filename,v\nx,1\n", "cf/y=2/a.csv": "filename,v\ny,2\n"}
CASES += ["select v from 'cf/*/*.csv' where filename = 'y'"]
OURS += [("select * from 'cs/*/*.csv' where filename like '%=3/%'", "a,b,y\n5,2.5,3\n"), ("select * from read_csv('cs/*/*.csv', hive_partitioning=false) where filename like '%=1/%'", "a,b\n1,2.0\n")]
TREE |= {"two/a=1/b=2/x.parquet": "select 1 v", "two/a=2/b=1/x.parquet": "select 2 v", "csv/x1.csv": "id,2024\n1,x\n2,y\n", "csv/x2.csv": "id,2024\n"}
KINDS = "bool int str dec dbl big".split()
TREE |= {"t/blob.parquet": "select '\\xFFa'::blob a", "t/time.parquet": "select time '10:20:30.5' a", "t/zone.parquet": "select timestamptz '2024-01-01 10:00:00+00' a", "t/span.parquet": "select interval '1 month 2 days' a", "t/map.parquet": "select map([1], ['x']) a", "t/map2.parquet": "select map(['k'], [2.5::double]) a"}
CASES += [f"from read_parquet(['t/{a}.parquet','t/{b}.parquet']{u})" for a, b in (("blob", "str"), ("str", "blob"), ("time", "str"), ("str", "zone"), ("ts", "zone"), ("zone", "ts"), ("date", "zone"), ("zone", "date"), ("time", "ts"), ("span", "str"), ("str", "span"), ("map", "map2"), ("map2", "map"), ("map", "str"), ("int", "span"), ("blob", "int")) for u in ("", ", union_by_name=true") if not u or (a, b) not in (("time", "ts"), ("map", "str"), ("int", "span"), ("blob", "int"))]  # DuckDB finds no common type for those.
CASES += [f"select a, typeof(a) t from read_parquet('t/{k}.parquet'{o})" for k in ("blob", "str") for o in (", binary_as_string=true", ", binary_as_string=false")]
CASES += [f"from read_parquet(['t/{a}.parquet','t/{b}.parquet']{u})" for a in KINDS + ["date", "ts"] for b in KINDS + ["date", "ts"] for u in ("", ", union_by_name=true") if not u or (a in KINDS) == (b in KINDS) or "str" in (a, b)]

def grow(tree, root):
    sql = ""
    for path, body in tree.items():
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        if path.endswith(".csv"): (root / path).write_text(body)
        else: sql += f"copy ({body}) to '{path}' (format parquet, row_group_size 2048);"
    code, _, err = run(["duckdb", "-no-agent"], sql, root) if sql else (0, "", "")
    assert code == 0, err

COLS = {"i": ["(range * 7 + {k})::int", "(range * 7 + {k})::bigint", "case when range % 5 = {k} % 5 then null else range + {k} end::bigint"], "f": ["(range % 9) / 4.0::double", "((range + {k}) % 11)::decimal(8,2)", "((range + {k}) % 11)::int"],
        "s": ["'s' || ((range + {k}) % 4)", "case when range % 3 = 0 then null else 'x' || range end"], "d": ["date '2024-01-01' + ((range + {k}) % 40)::int"], "b": ["(range + {k}) % 3 = 0"]}
WHERE = ["", "where i > {n}", "where s < 's2'", "where d >= date '2024-01-20'", "where i % 3 = 1 or f > 1", "where filename like '%{k}%'", "where p = {k}", "where p > 0 and i < {n}", "where q = 'v{k}'", "where p is null or b", "where p = {k} and q <> 'v{k}'", "where p in (0, 2) and i > {n}", "where p is not null and filename not like '%{k}.%'", "where p < {k} and s is null"]
WHAT = ["select *", "select count(*) c, sum(i) i, min(s) s, max(d) d, sum(f) f", "select s, count(*) c, min(i) i from {f} {w} group by s order by s nulls last", "select filename, count(*) c, max(i) i from {f} {w} group by filename order by filename",
        "select i, s from {f} {w} order by i desc nulls last, s nulls first, filename limit 20", "select p, count(distinct s) c, sum(f) f from {f} {w} group by p order by p nulls first",
        "select a.p, count(*) c, count(b.i) n, sum(b.i) s from {f} a {join} join {f} b on a.i = b.i and a.p <> b.p and {side}.p > {k} where {side2}.p is null or {side2}.p <> 1 group by a.p order by a.p nulls first",
        "select count(*) c, sum(a.i) s from {f} a join {f} b on a.i = b.i and a.s = b.s", "select q, i, row_number() over (partition by q order by i, s, f, d, b) r from {f} {w} order by q nulls first, i nulls first, r"]

def random_set(seed):
    R = random.Random(seed)
    with tempfile.TemporaryDirectory() as tmp:
        root, tree = pathlib.Path(tmp), {}
        csv, union, folders = R.random() < 0.3, R.random() < 0.5, R.choice([0, 1, 2])
        for k in range(R.randint(1, 7)):
            names = list(COLS)
            if union and k: names = R.sample(names, R.randint(2, 5))
            # DuckDB types CSV columns by their place when the order differs, and ends up with text.
            elif not csv and R.random() < 0.4: R.shuffle(names)
            cols = ", ".join(f"{R.choice(COLS[c]).format(k=k)} as {c}" for c in names)
            where = "".join(["", f"p={R.choice([k % 3, k % 3, '__HIVE_DEFAULT_PARTITION__'])}/", f"p={k % 3}/q=v{k}/"][folders])
            tree[f"{where}{k}.parquet"] = f"select {cols} from range({50 if not k else R.choice([200, 5000]) if csv else R.choice([0, 1, 5, 100, 5000])})"
        grow(tree, root)
        if csv:
            run(["duckdb", "-no-agent"], "".join(f"copy (from '{p}') to '{p[:-7]}csv' (format csv, header{R.choice(['', ', delimiter chr(59)'])});".replace("chr(59)", "'|'") for p in tree), root)
        ext = "csv" if csv else "parquet"
        paths = "'" + ("*/" * folders) + "*." + ext + "'" if R.random() < 0.7 else str([p.replace("parquet", ext) for p in R.sample(list(tree), len(tree))])
        f = f"read_{ext}({paths}{', union_by_name=true' if union else ''}{', header=true' if csv else ''})"
        bad = []
        for _ in range(6):
            n = R.randint(0, 200)
            what, w = R.choice(WHAT), R.choice(WHERE).format(n=n, k=R.randint(0, 5))
            q = what.format(f=f, w=w, k=R.randint(0, 2), join=R.choice(["inner", "left", "right", "full"]), side=R.choice("ab"), side2=R.choice("ab")) if "{f}" in what else f"{what} from {f} {w}"
            d = check(q, root)
            if d: bad.append((f"seed {seed}: {q}", d))
        return bad

if __name__ == "__main__":
    count, seed = (ARGS + [60, 1][len(ARGS):])[:2]
    with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(6) as pool:
        root = pathlib.Path(tmp)
        grow(TREE, root)
        (root / "link").symlink_to("x")
        fixed = [(q, d) for q, d in zip(CASES, pool.map(lambda q: check(q, root), CASES)) if d]
        for q, want in OURS:
            got = run([cmp.DUCK, "-csv"], q, root)[1]
            if got != want: fixed.append((q, f"gave {got!r}"))
        drawn = [x for r in pool.map(random_set, range(seed, seed + count)) for x in r]
        for q, d in fixed + drawn: print(f"FAIL {q}\n     {d}")
        print(f"{len(CASES) + len(OURS) - len(fixed)} of {len(CASES) + len(OURS)} cases and {count * 6 - len(drawn)} of {count * 6} queries on random files match DuckDB")
        sys.exit(bool(fixed or drawn))
