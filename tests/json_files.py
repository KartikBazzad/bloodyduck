#!/usr/bin/env python3
"""JSON files read here give what DuckDB reads from them, ours give the same there, and damaged ones are refused.

json_files.py                          everything
json_files.py fixed|random|copies|big  one part of it; random takes COUNT and SEED after it
json_files.py damage COUNT SEED        a longer round of damaged files
"""
import csv, json, os, pathlib, random, re, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
args, sys.argv = sys.argv[1:], [sys.argv[0], "none"]
import importlib.util
spec = importlib.util.spec_from_file_location("compare", pathlib.Path(__file__).with_name("compare.py"))
cmp = importlib.util.module_from_spec(spec); spec.loader.exec_module(cmp)
EXP = re.compile(r"(\de)(?:\+|(-)0)(?=\d)")
DUCK = ["duckdb", "-no-agent", "-csv", "-nullvalue", ""]

def run(cmd, q, cwd):
    p = subprocess.run([*cmd, "-c", q], capture_output=True, text=True, errors="replace", timeout=120, cwd=cwd)
    return p.returncode, p.stdout, p.stderr

def names(text): return next(csv.reader(text.splitlines()), None)

def check(q, cwd, theirs=None, ours=[]):
    """None when both give the same names and rows, or both refuse."""
    a, b = run([cmp.DUCK, *ours, "-csv"], q, cwd), run(DUCK, theirs or q, cwd)
    if a[0] not in (0, 1): return f"crashed with {a[0]}: {a[2][:300]}"
    if a[0] and b[0]: return None
    if a[0] or b[0]: return f"only {'DuckDB' if a[0] else 'BloodyDuck'} can do it: {(a[2] or b[2])[:300]}"
    if names(a[1]) != names(b[1]): return f"columns {names(a[1])}, DuckDB {names(b[1])}"
    # Doubles inside of lists and structs are compared as text, and we write 1e20 for 1e+20 and 1e-7 for 1e-07.
    a, b = [cmp.rows(EXP.sub(lambda m: m[1] + (m[2] or ""), x[1])) for x in (a, b)]
    return cmp.differ(a, b, "order by" in q, False)

FILES = {
    "a.json": '{"id": 1, "name": "Ann", "tags": ["x", "y"], "pos": {"x": 1.5, "y": 2}}\n{"id": 2, "name": null, "tags": [], "pos": null}\n{"name": "Cy", "id": 3, "more": true}\n',
    "arr.json": '[{"id": 1, "v": "a"}, {"id": 2, "v": "b,]}"},\n {"id": 3}]\n', "pretty.json": '[\n  {\n    "id": 1,\n    "s": "x\\ny"\n  },\n  {\n    "id": 2,\n    "s": "q\\"{"\n  }\n]',
    "free.json": '{"id": 1,\n "v": [1,\n2]}{"id": 2, "v": []}\n\n  {"id":3}', "one.json": '{"only": {"a": [1, 2]}}', "bom.json": '\ufeff{"a": 1}\n{"a": 2}\n', "crlf.json": '{"a": 1}\r\n{"a": 2}\r\n',
    "scalars.json": '1\n2\n3.5\n', "texts.json": '"a"\n"b"\nnull\n', "lists.json": '[1, 2]\n[3]\n', "listarr.json": '[1, 2, 3]', "mixed.json": '1\n"a"\n{"b": 2}\n[1]\n', "empty.json": "", "blank.json": "  \n\n ", "none.json": "[]",
    "emptyobj.json": '{}\n{}\n', "types.json": '{"i": 1, "f": 1.5, "b": true, "d": "2024-01-02", "t": "2024-01-02T10:04:05", "s": "x", "n": null, "big": 9223372036854775807, "e": 1e3, "neg": -5, "mix": 1, "dt": "2024-01-01", "l": [1, 2.5], "m": [1, "a"]}\n'
        '{"i": -2, "f": 2, "b": false, "d": "1999-12-31", "t": "2024-01-02T03:04:05", "s": "2024-01-01", "n": null, "big": 1, "e": 0.1, "neg": 5, "mix": "z", "dt": "2024-01-01 10:00:00", "l": [], "m": [{"q": 1}]}\n',
    "late.json": '{"a": 1}\n' * 30 + '{"a": "word", "b": 5}\n', "dup.json": '{"a": 1, "a": 2}\n', "case.json": '{"a": 1, "A": 2}\n{"A": 5}\n', "esc.json": '{"a\\u0062": "\\u00e9\\ud83e\\udd86\\/\\t", "sp ace": "", "q\\"q": "\\\\"}\n',
    "broken.json": '{"a": 1}\n{"a": \n{"a": 3}\n', "broken2.json": '{"a": 1}\n{"a": 2} x\n{"a": 3}\n', "trunc.json": '[{"a": 1}, {"a": 2}', "comma.json": '[{"a": 1},]', "nocomma.json": '[{"a": 1} {"a": 2}]', "after.json": '[{"a": 1}] {"a": 2}', "arrs.json": '[{"a": 1}]\n[{"a": 2}]\n',
    "ctl.json": '{"a": "x\ty"}\n', "nan.json": '{"a": NaN}\n', "single.json": "{'a': 1}\n", "deep.json": '{"a": ' + '[' * 30 + ']' * 30 + '}\n', "nested.json": '{"a": [{"b": 1, "c": [{"d": null}]}, {"b": 2.5, "e": "x"}], "z": {}}\n{"a": [null], "z": {}}\n',
    "m/1.json": '{"a": 1, "b": "x"}\n', "m/2.json": '{"a": 2.5}\n{"a": 3}\n', "m/3.json": '[{"c": true, "a": 9}]', "s/1.json": '{"a": 1}\n', "s/2.json": '{"a": "t"}\n', "h/y=2023/r=eu/a.json": '{"v": 1}\n', "h/y=2024/r=us/a.json": '{"v": 2}\n{"v": 3}\n',
    "two.json": '{"a": 1} {"a": 2}\n{"a": 3}\n', "br.json": '{"a": 1}\n{"a": \n{"a": 3}\n{"a": 4, "b": "x"}\n', "odd.json": '{"a": 1}\n{"a": 2, "a": 3}\nnull\n[1]\n5\n{"b": 1}\n',
    "x.ndjson": '{"a": 1}\n{"a": 2}\n', "x.jsonl": '{"a": 1}\n', "x.txt": '{"a": 1}\n', "strnum.json": '{"a": "1", "b": "1.5"}\n{"a": "22", "b": "x"}\n', "nulls.json": '{"a": null}\n{"a": 1}\n{"a": null}\n', "nl.json": '{"a": "x\\ny"}\n[1]\n', "words.json": "tru\n",
    "objs.json": '{"a": 1}\n5\n{"a": 2}\n', "lone.json": '{"a": "\\ud83e"}\n', "lead.json": '{"a": 01}\n', "plus.json": '{"a": +1}\n', "dot.json": '{"a": 1.}\n', "huge.json": '{"a": 1e999}\n', "num.json": '{"a": 1.0}\n{"a": 2}\n', "tiny.json": '{"a": 0.1, "b": -0.0, "c": 12345678.123456789}\n'}
CASES = """from 'a.json'
select id, name, tags[1] t, pos.x, more from 'a.json' where id <> 2
select count(*) from 'a.json'
select sum(id) from 'a.json' where name is not null
from read_json('a.json')
from read_json_auto('a.json')
from 'arr.json'
from 'pretty.json'
from 'free.json'
from read_json('free.json', format='unstructured')
from read_json('free.json', format='newline_delimited')
from 'one.json'
from 'bom.json'
from 'crlf.json'
from 'scalars.json'
from 'texts.json'
from 'lists.json'
from 'listarr.json'
from 'mixed.json'
from 'types.json'
select typeof(f), typeof(b), typeof(d), typeof(t), typeof(s), typeof(big), typeof(e), typeof(mix), typeof(dt), typeof(l), typeof(m) from 'types.json' limit 1
from 'late.json'
from read_json('late.json', sample_size=5)
from read_json('late.json', sample_size=5, ignore_errors=true)
select a from read_json('late.json', columns={a: 'VARCHAR'})
from read_json('late.json', sample_size=-1)
from 'case.json'
from 'esc.json'
from 'broken.json'
from read_json('broken.json', format='nd', columns={a: 'INT'}, ignore_errors=true)
from 'broken2.json'
from 'trunc.json'
from 'comma.json'
from 'nocomma.json'
from 'ctl.json'
from 'single.json'
from 'deep.json'
from 'nested.json'
from read_json('m/*.json')
from read_json('m/*.json', union_by_name=true)
from read_json(['m/2.json', 'm/1.json'])
from read_json('m/*.json', filename=true)
from 's/*.json'
from 'h/*/*/*.json'
select r, sum(v) from 'h/**/*.json' where y = 2024 group by r
from read_json('h/**/*.json', hive_partitioning=false)
from 'x.ndjson'
from 'x.jsonl'
from read_json('x.txt')
from read_ndjson('x.txt')
from read_ndjson_auto('a.json')
from read_ndjson('arr.json')
from read_json('arr.json', format='array')
from read_json('a.json', format='array')
from read_json_objects('a.json')
from read_json_objects('arr.json')
from read_ndjson_objects('a.json')
from read_json('a.json', records=false)
from read_json('a.json', records=true)
from read_json('scalars.json', records=true)
from read_json('scalars.json', records=false)
from read_json('objs.json')
from 'strnum.json'
from read_json('strnum.json', convert_strings_to_integers=true)
from read_json('a.json', columns={id: 'INTEGER', tags: 'VARCHAR[]', pos: 'STRUCT(x DOUBLE)'})
from read_json('a.json', columns={id: 'INTEGER', nope: 'DATE'})
from read_json('a.json', columns={name: 'INTEGER'})
from read_json('a.json', columns={name: 'INTEGER'}, ignore_errors=true)
from read_json('a.json', columns={pos: 'JSON', id: 'VARCHAR'})
from read_json('a.json', columns={pos: 'VARCHAR', tags: 'VARCHAR'})
from read_json('a.json', columns={})
from read_json('a.json', columns=5)
from read_json('a.json', columns={id: 'NOTYPE'})
from read_json('a.json', nope=1)
from read_json('a.json', format='what')
from read_json('missing.json')
from read_json('a.json', maximum_depth=1)
from read_json('nested.json', maximum_depth=2)
from 'nulls.json'
from 'lone.json'
from 'lead.json'
from 'plus.json'
from 'dot.json'
from 'num.json'
from 'tiny.json'
from 'words.json'
from 'nl.json'
from read_json('types.json', columns={i: 'DOUBLE', f: 'DECIMAL(5,2)', b: 'VARCHAR', d: 'TIMESTAMP', e: 'BIGINT', l: 'INT[]', m: 'JSON[]', mix: 'JSON'})
select j->>'a' from (select {a: 1}::json j)
create table t as from 'a.json'; select * from t order by id
create table t (id int, name varchar, more bool); copy t from 'a.json'; select * from t order by id
create table t (id int, v varchar); copy t from 'arr.json' (format json, array true); from t
create table t (id int, v varchar); copy t from 'arr.json' (array true); from t
create table t (id int, v varchar); copy t from 'x.txt' (format json); from t
create table t (a date); copy t from 'x.ndjson'; from t
create table t (a int); copy t from 'm/*.json'; from t
create table t (a varchar, b int); insert into t by name select a from 'x.ndjson'; from t
select a.id, b.v from 'a.json' a join 'arr.json' b using (id) order by 1
select unnest(tags) from 'a.json'
describe from 'a.json'
from read_json('a.json', sample_size=0)
from read_json(['a.json', 'missing.json'])
from read_json('a.json', auto_detect=false)
from 'two.json'
from read_json('two.json', format='nd')
from 'br.json'
from read_json('br.json', ignore_errors=true)
from read_json('br.json', ignore_errors=true, format='nd')
from read_json('pretty.json', ignore_errors=true)
from read_json_objects('br.json', ignore_errors=true, format='nd')
from read_json('odd.json')
from read_json('odd.json', ignore_errors=true)
from read_json('odd.json', columns={a: 'INT'})
from read_json_objects('odd.json')
from read_json('scalars.json', columns={a: 'DOUBLE'})
from read_json('scalars.json', columns={a: 'DOUBLE'}, records=true)
from read_json('scalars.json', columns={a: 'DOUBLE', b: 'INT'})
from read_json('listarr.json', columns={a: 'VARCHAR'})
select count(*) from 'br.json'
from read_json('none.json', columns={a: 'INT'})
from read_json('empty.json', columns={a: 'INT'})""".splitlines()

def fixed(tmp):
    for name, text in FILES.items():
        p = pathlib.Path(tmp, name); p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(text.encode("utf-8", "surrogatepass"))
    def one(q):
        d = check(q, tmp)
        if d: print(f"FAIL {d}\n     {q}", flush=True)
        return not d
    with ThreadPoolExecutor(6) as pool: return list(pool.map(one, CASES))

# ---------------------------------------------------------------- random files

CHARS = ["a", "b", "é", "🦆", " ", '"', "\\", "/", "\n", "\t", "{", "}", "[", "]", ",", ":", "\u0001", "'", "0", "null", '\\"', "x" * 9]

def text(R): return "".join(R.choice(CHARS) for _ in range(R.choice([0, 1, 2, 5, 12]))) + R.choice(["", "k", "word"])

def kind(R, deep=0):
    """How to make the values of a column."""
    k = R.choice(["int", "int", "float", "bool", "text", "text", "word", "date", "time", "mix"] + ["list", "object"] * (deep < 3))
    if k == "list": return k, kind(R, deep + 1)
    if k == "object": return k, [(n, kind(R, deep + 1), R.choice([0, 0, 0.3])) for n in R.sample(["p", "q", "long name", "r\"s", "é", "t"], R.randint(1, 4))]
    return k, None

def value(R, k, nulls=0.12):
    if R.random() < nulls: return None
    k, x = k
    if k == "int": return R.choice([R.randint(0, 9), R.randint(-10**6, 10**6), R.randint(-2**62, 2**62)])
    if k == "float": return R.choice([R.randint(-1000, 1000) / 8, R.random(), R.random() * 10.0 ** R.randint(-12, 25), float(R.randint(-5, 5))])
    if k == "bool": return R.random() < 0.5
    if k == "text": return text(R) + "z"
    if k == "word": return R.choice(["red", "green", "blue"])
    if k == "date": return f"20{R.randint(10, 29)}-{R.randint(1, 12):02}-{R.randint(1, 28):02}"
    if k == "time": return f"20{R.randint(10, 29)}-{R.randint(1, 12):02}-{R.randint(1, 28):02} {R.randint(0, 23):02}:{R.randint(0, 59):02}:{R.randint(0, 59):02}"
    if k == "mix": return R.choice([1, "a", [1, "b"], {"x": 1}, True, 2.5, [], [None]])
    if k == "list": return [value(R, x) for _ in range(R.choice([0, 1, 2, 3, 7]))]
    return {n: value(R, y) for n, y, gone in x if R.random() >= gone}

def dump(R, v, spaced):
    """The JSON of a value, with white space in odd places if `spaced`."""
    w = (lambda: R.choice(["", "", " ", "  ", "\t"] + ["\n", "\r\n "] * (spaced > 1))) if spaced else (lambda: "")
    if isinstance(v, dict): return "{" + ",".join(w() + dump(R, k, 0) + w() + ":" + w() + dump(R, x, spaced) + w() for k, x in v.items()) + "}"
    if isinstance(v, list): return "[" + ",".join(w() + dump(R, x, spaced) + w() for x in v) + "]"
    return json.dumps(v, ensure_ascii=R.random() < 0.5)

def write(R, path, rows):
    form = R.choice(["lines", "lines", "spaced lines", "array", "array in lines", "pretty", "free"])
    if form == "lines": s = "".join(dump(R, r, 0) + "\n" for r in rows)
    elif form == "spaced lines": s = "".join(" " * R.randint(0, 2) + dump(R, r, 1) + R.choice(["\n", " \r\n", "\n\n"]) for r in rows)
    elif form == "array": s = "[" + ",".join(dump(R, r, R.choice([0, 2])) for r in rows) + "]" + R.choice(["", "\n"])
    elif form == "array in lines": s = "[\n" + ",\n".join("\t" + dump(R, r, 0) for r in rows) + "\n]\n"
    elif form == "pretty": s = json.dumps(rows, indent=2)
    else: s = "".join(dump(R, r, 2) + R.choice([" ", "\n", "\n\n\t"]) for r in rows)
    # DuckDB takes values for lines when the first one is on a line of its own.
    if form == "free": s = s[:1] + "\n" + s[1:]
    pathlib.Path(path).write_text(s, newline="")
    return form

def any_type(k):
    k, x = k
    if k == "list": return any_type(x) + "[]"
    if k == "object": return "STRUCT(" + ", ".join('"' + n.replace('"', '""') + '" ' + any_type(y) for n, y, _ in x) + ")"
    return {"int": "BIGINT", "float": "DOUBLE", "bool": "BOOLEAN", "text": "VARCHAR", "word": "VARCHAR", "date": "DATE", "time": "TIMESTAMP", "mix": "JSON"}[k]

def one_random(x):
    seed, tmp = x
    R = random.Random(seed)
    names = R.sample(["a", "b", "Cee", "d e", 'f"g', "h", "éa", "j"], R.randint(1, 6))
    kinds = [(n, kind(R), R.choice([0, 0, 0, 0.4])) for n in names]
    cwd = f"{tmp}/r{seed}"; os.mkdir(cwd)
    forms, n = [], 0
    for f in range(R.choice([1, 1, 2, 3])):
        rows = []
        for _ in range(R.choice([1, 5, 60, 400])):
            row = {"id": n, **{k: value(R, y) for k, y, gone in kinds if R.random() >= gone}}
            if R.random() < 0.1: row = dict(R.sample(list(row.items()), len(row)))
            rows.append(row); n += 1
        forms.append(write(R, f"{cwd}/{f}.json", rows))
    q = lambda c: '"' + c.replace('"', '""') + '"'
    columns = "{" + ", ".join(f"{q(c)}: '{any_type(y)}'" for c, y, _ in [("id", ("int", None), 0)] + kinds) + "}"
    some = R.choice(names)
    asks = ["from read_json('*.json', union_by_name=true) order by id", f"select id, {q(some)} from read_json('*.json', union_by_name=true) where id % 3 = 1 order by id", "select count(*) from '*.json'",
        f"from read_json('*.json', columns={columns}) order by id", f"select {q(some)} from read_json('*.json', columns={columns}) order by id", f"select count(*), count({q(some)}) c, max(id) from read_json('*.json', columns={columns})"]
    got = []
    for a in asks:
        d = check(a, cwd)
        got.append(not d)
        if d: print(f"FAIL random {seed} {forms}: {d}\n     {a}", flush=True)
    return got

# ---------------------------------------------------------------- writing

MADE = ["select range i, 'x' || range % 9 s from range(5) where range > 9", "select range id, case when range % 3 = 0 then null else 'é\"\\ ' || chr(10) || range end s, range / 8 f, range % 2 = 0 b from range(5000) order by id",
  "select 1.50::decimal(9,2) a, -0.05::decimal(4,2) b, 7::decimal(5,0) c, 123456789012.125::decimal(38,3) d, date '2024-02-29' e, timestamp '2024-01-01 01:02:03.5' f, 0.1 g, 1e20::double h, -0.0::double i, null j",
  "select range i, [range, null] l, {'a': range, 'b': ['x', null], 'c': {'d': null}} s, [{'k': range}] ls, [] e from range(300) order by i", "select 1 \"a\"\"b\", 2 \"c d\", 3 \"é\", 4 \"x\\y\"",
  "select '{\"a\": [1, 2.50]}'::json j, 'null'::json n, null::json z, ['1'::json] l", "select range i, {'a': range, 'd': null, 'e': [null]} s, null z from range(9) order by i", "select range i, repeat('ab', range::int * 9) t from range(300) order by i", "select 9223372036854775807 a, chr(1) || chr(9) || '/' b, '' c", "select range % 3 g, list(range order by range) l from range(10000) group by g order by g"]

def made(x):
    k, tmp = x
    q, cwd, ok = MADE[k], f"{tmp}/m{k}", []
    os.mkdir(cwd)
    def load(name): t = pathlib.Path(cwd, name).read_text(); return json.loads(t) if t.startswith("[") else [json.loads(l) for l in t.split("\n") if l]
    for form, options in (("lines", ""), ("array", " (format json, array true)")):
        for cmd, who in (([cmp.DUCK], "ours"), (DUCK, "duck")):
            r = run(cmd, f"copy ({q}) to '{who}-{form}.json'{options}", cwd)
            if r[0]: print(f"FAIL writing {k} with {who}: {r[2][:300]}"); return [False]
        a, b = [pathlib.Path(cwd, f"{w}-{form}.json") for w in ("ours", "duck")]
        same = load(a.name) == load(b.name) and (k != 0 or a.read_text() == b.read_text()) and a.read_text().count("\n") == b.read_text().count("\n")
        if not same: print(f"FAIL written {form} of {q}\n     ours   {a.read_text()[:300]!r}\n     DuckDB {b.read_text()[:300]!r}")
        ok.append(same)
    if k == 0: return ok
    # Read back by both, into a table, and out of it again.
    for t in ("from 'ours-lines.json'", "from read_json('ours-array.json')", "create table t as from 'ours-lines.json'; create table u as from t limit 0; copy u from 'ours-array.json' (format json, array true); from u"):
        d = check(t, cwd); ok.append(not d)
        if d: print(f"FAIL reading back {q}: {d}\n     {t}")
    if "range i," in q:
        r = run([cmp.DUCK], f"copy (select *, i % 4 p from ({q})) to 'parts' (format json, partition_by (p))", cwd)
        d = r[2] if r[0] else check(f"select count(*), sum(i), sum(p) from read_json('parts/*/*.json')", cwd); ok.append(not d)
        if d: print(f"FAIL folders of {q}: {d}")
    return ok

# ---------------------------------------------------------------- big files

def big(x):
    """Files that are cut into pieces, with everything in their texts that could be taken for a border."""
    form, limit, tmp = x
    R = random.Random(form + limit)
    nasty = ['\\', '"', '\\"', "},{", "}\n{", "]", "[", ",", '"}', "\\\\", "é", " ", "null,"]
    pool = ["".join(R.choice(nasty) for _ in range(R.randint(0, 60))) for _ in range(500)] + ["\\" * 200001, '"' * 100000]
    rows = [{"i": i, "s": pool[R.randrange(len(pool) - (i % 5000 > 0) * 2)], "l": [{"v": i % 7, "w": pool[i % 500]}] * (i % 4)} for i in range(60000)]
    path = f"{tmp}/big-{form.replace(' ', '')}{limit}.json"
    s = {"lines": lambda: "".join(json.dumps(r) + "\n" for r in rows), "array": lambda: json.dumps(rows), "pretty": lambda: json.dumps(rows, indent=1), "free": lambda: "\n".join(json.dumps(r, indent=1) for r in rows)}[form]()
    pathlib.Path(path).write_text(s)
    memory = ["-memory", limit] if limit else []
    ok = []
    def ask(q, want):
        r = run([cmp.DUCK, *memory, "-csv"], q, tmp); got = cmp.rows(r[1])[-1] if r[0] == 0 else r[2][:300]
        ok.append(got == want)
        if got != want: print(f"FAIL big {form} {limit}: {got}, not {want}\n     {q}")
    n, total, letters = len(rows), sum(r["i"] for r in rows), sum(len(r["s"]) for r in rows)
    ask(f"select count(*) from '{path}'", [str(n)])
    ask(f"select count(*), sum(i), sum(length(s)), count(distinct i), sum(len(l)), sum(l[1].v) from '{path}'", [str(v) for v in (n, total, letters, n, sum(len(r["l"]) for r in rows), sum(r["l"][0]["v"] for r in rows if r["l"]))])
    ask(f"copy (select * from '{path}' order by s, i) to '{path}.out.json' (array {'true' if form == 'array' else 'false'}); select count(*), sum(i), sum(length(s)), count(distinct i) from '{path}.out.json'", [str(v) for v in (n, total, letters, n)])
    os.remove(path); pathlib.Path(path + ".out.json").unlink(missing_ok=True)
    return ok

# ---------------------------------------------------------------- damage

def damage(x):
    seed, tmp = x
    R = random.Random(seed)
    k = kind(R)
    rows = [{"id": i, "a": value(R, k, 0.1), "b": R.choice(["x", 1.5, None])} for i in range(R.choice([1, 3, 20]))]
    form = R.choice(["nd", "array"])
    s = "".join(dump(R, r, 1) + "\n" for r in rows) if form == "nd" else "[" + ",\n".join(dump(R, r, 2) for r in rows) + "]"
    for _ in range(R.choice([1, 1, 1, 2, 5])):
        at = R.randrange(len(s) + 1); what = R.randrange(4)
        s = s[:at] if what == 0 and R.random() < 0.5 else s[:at] + R.choice('{}[],:"\\ \n0-+.eEtfnu\x01/') + s[at + (what > 1):] if what else s[:at] + s[at + R.randint(1, 4):]
    # DuckDB passes over a file with a single wrong character, and takes an array that ends with a comma.
    if len(s.strip()) < 2 or s.rstrip().endswith(","): s += "{x"
    path = f"{tmp}/d{seed}.json"
    pathlib.Path(path).write_text(s, newline="")
    q = R.choice([f"from read_json('{path}', format='{form}', columns={{id: 'JSON', a: 'JSON', b: 'JSON'}})", f"from read_json('{path}', format='nd', columns={{id: 'VARCHAR', a: 'JSON'}}, ignore_errors=true)" if form == "nd" else f"from read_json_objects('{path}', format='array')"])
    d = check(q, tmp)
    if d: print(f"FAIL damaged {seed}: {d}\n     {q}\n     {s[:300]!r}")
    # The guesses may differ from DuckDB's for broken files, but nothing may crash.
    codes = [run([cmp.DUCK, "-csv"], o, tmp)[0] for o in (f"from '{path}'", f"from read_json('{path}', ignore_errors=true)")]
    if any(c not in (0, 1) for c in codes): print(f"FAIL damaged {seed} crashed: {s[:300]!r}")
    os.remove(path)
    return not d and all(c in (0, 1) for c in codes)

if __name__ == "__main__":
    part = args[0] if args else ""
    ok = True
    with tempfile.TemporaryDirectory() as tmp:
        if part in ("", "fixed"):
            got = fixed(tmp); print(f"{sum(got)} of {len(got)} fixed cases match DuckDB", flush=True); ok &= all(got)
        if part in ("", "random"):
            count, seed = [int(x) for x in args[1:3]] if len(args) > 2 else (150, 1)
            with ThreadPoolExecutor(5) as pool: got = [x for r in pool.map(one_random, [(seed * 1000 + k, tmp) for k in range(count)]) for x in r]
            print(f"{sum(got)} of {len(got)} queries on random files match DuckDB", flush=True); ok &= all(got)
        def part_of(name, f, work, what, jobs=5):
            with ThreadPoolExecutor(jobs) as pool: got = [y for r in pool.map(f, work) for y in (r if isinstance(r, list) else [r])]
            print(f"{sum(got)} of {len(got)} {what}", flush=True); return all(got)
        if part in ("", "copies"): ok &= part_of("copies", made, [(k, tmp) for k in range(len(MADE))], "written files match DuckDB's")
        if part in ("", "big"): ok &= part_of("big", big, [(f, m, tmp) for f in ("lines", "array", "pretty", "free") for m in ("", "2MB")], "queries on big files are right", 2)
        if part in ("", "damage"):
            count, seed = [int(x) for x in args[1:3]] if part == "damage" and len(args) > 2 else (300, 1)
            ok &= part_of("damage", damage, [(seed * 100000 + k, tmp) for k in range(count)], "damaged files give what DuckDB gives, and nothing crashes")
    sys.exit(not ok)
