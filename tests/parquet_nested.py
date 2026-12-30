#!/usr/bin/env python3
"""Lists, structs, maps and rarer types in Parquet files: DuckDB's files read the same here, ours read the same there, files laid out
as other programs do it give the values that went in, and damaged ones are refused.

parquet_nested.py                            everything
parquet_nested.py copies|made|kinds|trees [SEED]   one part of it
parquet_nested.py damage COUNT SEED          a longer round of damaged files
"""
import csv, importlib.util, itertools, pathlib, random, re, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
args, sys.argv = sys.argv[1:], [sys.argv[0]]
spec = importlib.util.spec_from_file_location("parquet", pathlib.Path(__file__).with_name("parquet.py"))
P = importlib.util.module_from_spec(spec); spec.loader.exec_module(P)
csv.field_size_limit(1 << 30)
cmp, must, struct, num = P.cmp, P.must, P.struct, P.num
DUCK = ["duckdb", "-no-agent", "-csv", "-nullvalue", "", "-c"]

ROWS = """select range id, case when range % 7 = 0 then null else [case when x % 3 = 0 then null else x * range end for x in range(range % 5)] end li,
  case when range % 11 = 0 then null else {{'a': case when range % 4 = 0 then null else range end, 'b': 'k' || range % 9, 'd': (range / 8)::decimal(12,2), 'w': ((range - 9)::decimal(9,0) * 12345678901234567890.1234)::decimal(38,4), 'f': range / 4::double,
    't': timestamp '2020-01-01' + to_seconds(range), 'dt': date '2020-01-01' + (range % 50)::int, 'o': range % 2 = 0}} end s,
  [{{'k': range % 5, 'v': ['x' || range, null, 'y z, ''']}}, null, {{'k': null, 'v': []}}][:range % 4] ls,
  {{'l': [[range], [], null, [null, 3]][:range % 5], 'in': case when range % 3 = 0 then null else {{'p': case when range % 5 = 0 then null else {{'q': range}} end}} end}} deep,
  ['only'] c, []::int[] e, null::varchar[] nn, [null, null]::double[] nd, 'flat' || range % 3 flat from range({n})"""
QUERIES = ["select * from {f} order by id", "select sum(list_sum(li)), count(s), max(s), min(ls), count(distinct deep), max(s.w), count(e), count(nn), sum(s.f) from {f}",
  "select flat, sum(s.a), max(len(ls)), min(s.dt) from {f} where id > 20 and s.o group by flat order by flat", "select id, unnest(li) u from {f} where id < 300 order by id, u nulls last",
  "select id, deep.\"in\".p.q, ls[1].v[2], li[-1] from {f} where id % 5 = 3 order by id"]

def files(tmp):
    for k, (version, codec, (n, group), limit) in enumerate(itertools.product(("v1", "v2"), ("uncompressed", "snappy", "zstd"), ((0, 2048), (1, 2048), (3000, 2048), (20000, 122880)), ("", ", dictionary_size_limit 1"))):
        yield f"{tmp}/{k}.parquet", n, f"codec {codec}, parquet_version {version}, row_group_size {group}{limit}"

def one(x):
    path, n, options = x
    must(["duckdb", "-no-agent", "-c", f"copy ({ROWS.format(n=n)}) to '{path}' (format parquet, {options})"])
    ours, table = path.replace(".parquet", "-ours.parquet"), path.replace(".parquet", "-table.parquet")
    must([cmp.DUCK, "-c", f"copy (select * from '{path}') to '{ours}'; create table t as from '{path}'; copy t to '{table}'"])
    read = [P.same(f"nested {n} rows [{options}]", q, path, path) for q in QUERIES]
    return read, [f(f"our copy of nested {n} rows [{options}]", q, o, path) for q in QUERIES for f, o in ((P.same, ours), (P.theirs, ours), (P.same, table))]

# Results written here, which DuckDB must read as it computes them itself.
MADE = ["select {'element1': 1, 'element2': 'x'} r, [null] n, [] e, {'a': null} s, [[1, 2], [3]] ll, null z", "select [1] l, {'a': [1]} s where false", "select null::int[][] l, null::struct(a int, b varchar[]) s from range(5000)",
  "select range i, [range, null, 3]::smallint[] l from range(80)", "select range i, case when range < 4000 then [] else [range] end l, case when range < 4000 then null else {'a': range} end s from range(9000)",
  "select range i, [repeat('ab', range::int * 9), '', null] l from range(300)", "select 1 i, range(200000) l", "select range i, {'a': {'b': {'c': [{'d': [range]}]}}} s from range(3000)",
  "select range i, {'big': ((range - 250)::decimal(9,0) * 98765432109876543210987.123)::decimal(38,3), 'small': (range % 90)::decimal(4,1), 'nan': 'nan'::double, 'inf': '-inf'::float} s from range(500)",
  "select range i, case when range % 7 = 0 then null else to_json({'a': range % 9, 'b': [null, 'x']}) end j, [to_json(range % 3), null] l, {'q': to_json('t' || range)} s from range(5000)",
  "select range % 3 i, list(range order by range) l, list({'k': range, 't': 'v' || range} order by range) s from range(10000) group by range % 3"]

NAMED, UNNAMED = "{'element1': 1, 'element2': 'x'}", "row(1, 'x')"

def made(x):
    k, tmp = x
    path, back, parts = f"{tmp}/made{k}.parquet", f"{tmp}/made{k}-back.parquet", f"{tmp}/made{k}-parts"
    # Fields without a name get one in a file.
    must([cmp.DUCK, "-c", f"copy ({MADE[k].replace(NAMED, UNNAMED)}) to '{path}'; create table t as from '{path}'; create table u as select * from t where false; copy u from '{path}'; copy u to '{back}'"])
    asks = [f"select * from '{path}' order by 1", f"select * from '{back}' order by 1"]
    want = cmp.rows(must(DUCK + [f"select * from ({MADE[k]}) order by 1"]))
    if k in (3, 4, 7):
        must([cmp.DUCK, "-c", f"copy (select *, i % 4 p from '{path}') to '{parts}' (format parquet, partition_by (p))"])
        asks.append(f"select * exclude (p) from '{parts}/*/*.parquet' order by 1")
    got = []
    for q in asks:
        for cmd in (DUCK, [cmp.DUCK, "-csv", "-c"]):
            d = cmp.differ(cmp.rows(must(cmd + [q])), want, True, False)
            if d: print(f"FAIL {cmd[0]}: {q}: {d}\n     {MADE[k]}", flush=True)
            got.append(not d)
    return got

# ---------------------------------------------------------------- files as others write them
# A schema is a tree of these. `rep` is 0 for what must be there, 1 for what may be missing, 2 for what repeats.
class Part:
    def __init__(self, name, rep, kids=None, note=(), leaf=None): self.name, self.rep, self.kids, self.note, self.leaf, self.found = name, rep, kids or [], note, leaf, []
    def leaves(self): return [self] if self.leaf else [x for k in self.kids for x in k.leaves()]

LIST, MAP, OLD_MAP = [(6, "i32", 3)], [(6, "i32", 1)], [(6, "i32", 2)]
NEW_LIST, NEW_MAP = [(10, "struct", struct((3, "struct", struct())))], [(10, "struct", struct((2, "struct", struct())))]

def draw(R, name, deep, rep=None, always=False):
    """A random type: its part of the schema, a way to make values for it, how they print, and whether DuckDB shows it otherwise."""
    if rep is None: rep = 0 if always else R.choice([0, 1, 1])
    may = lambda make: (lambda: None if rep == 1 and R.random() < 0.25 else make())
    # What goes into the file for a value, and what must be printed for it, side by side.
    pick = R.random() * (0.6 if rep == 2 else 1)
    if deep == 0 or pick < 0.3:
        kind = R.choice(["int", "long", "text", "real", "flag"])
        make = {"int": lambda: R.randrange(-2**31, 2**31), "long": lambda: R.choice([R.randrange(-2**63, 2**63), 5]), "text": lambda: R.choice(["pear", "plum", f"w{R.randrange(999)}x"]), "real": lambda: R.randrange(-4000, 4000) / 8, "flag": lambda: R.random() < 0.5}[kind]
        note = [(6, "i32", 0)] if kind == "text" else []
        def both():
            v = make()
            return v, str(v).lower() if kind == "flag" else str(v)
        return Part(name, rep, leaf=kind, note=note), may(both), False
    if pick < 0.6:
        drawn = [draw(R, "abcd"[i], deep - 1) for i in range(R.randrange(1, 5))]
        def both():
            got = [d[1]() for d in drawn]
            return [g and g[0] for g in got], "{" + ", ".join(f"'{d[0].name}': {g[1] if g else 'NULL'}" for d, g in zip(drawn, got)) + "}"
        return Part(name, rep, [d[0] for d in drawn]), may(both), any(d[2] for d in drawn)
    some = lambda: R.choice([0, 0, 1, 2, 3, 9])
    if pick < 0.7:
        key, value = draw(R, "key", 0, always=True), draw(R, "value", deep - 1)
        def both():
            got = [(key[1](), value[1]()) for _ in range(some())]
            return [[[k[0], v and v[0]] for k, v in got]], "{" + ", ".join(f"{k[1]}={v[1] if v else 'NULL'}" for k, v in got) + "}"
        note = R.choice([MAP, OLD_MAP, NEW_MAP])
        return Part(name, rep, [Part(R.choice(["key_value", "map", "entries"]), 2, [key[0], value[0]])], note=note), may(both), value[2] or note is NEW_MAP
    way = R.choice(["usual", "usual", "bag", "new", "bare leaf", "array", "tuple", "two fields", "alone"])
    if way in ("usual", "bag", "new"):
        item = draw(R, {"usual": "element", "bag": "array_element", "new": "item"}[way], deep - 1)
        # If the only field of what repeats is itself repeated, it is a struct, not a wrapper.
        while item[0].rep == 2: item = draw(R, item[0].name, deep - 1)
        def both():
            got = [item[1]() for _ in range(some())]
            return [[[g and g[0]] for g in got]], "[" + ", ".join(g[1] if g else "NULL" for g in got) + "]"
        return Part(name, rep, [Part({"usual": "list", "bag": "bag", "new": "list"}[way], 2, [item[0]])], note=NEW_LIST if way == "new" else LIST), may(both), item[2] or way == "new"
    # The element itself is what repeats, so it cannot be missing.
    while True:
        item = draw(R, {"array": "array", "tuple": f"{name}_tuple"}.get(way, "element"), 0 if way == "bare leaf" else max(deep - 1, 1), 2)
        n = len(item[0].kids)
        if way == "bare leaf" or (way == "two fields" and (n > 1 or n == 1 and item[0].kids[0].rep == 2)) or (way in ("array", "tuple") and n == 1) or way == "alone": break
    def items():
        got = [item[1]() for _ in range(some())]
        return [g[0] for g in got], "[" + ", ".join(g[1] for g in got) + "]"
    if way == "alone": item[0].name = name; return item[0], items, item[2] or n == 1
    def both(): v, text = items(); return [v], text
    return Part(name, rep, [item[0]], note=LIST), may(both), item[2] or way in ("array", "tuple")

def levels(p, d, r):
    p.d, p.r = d + (p.rep > 0), r + (p.rep == 2)
    for k in p.kids: levels(k, p.d, p.r)
def none(p, d, r):
    for x in p.leaves(): x.found.append((r, d, None))
def put(p, v, d, r):
    if p.rep == 2:
        if not v: none(p, d, r)
        for i, x in enumerate(v): inside(p, x, d + 1, p.r if i else r)
    elif p.rep == 1 and v is None: none(p, d, r)
    else: inside(p, v, d + p.rep, r)
def inside(p, v, d, r):
    if p.leaf: p.found.append((r, d, v))
    else:
        for k, x in zip(p.kids, v): put(k, x, d, r)

PHYS = {"flag": 0, "int": 1, "long": 2, "real": 5, "text": 6}
def encode(R, kind, v, encoding):
    if kind in KINDS:
        phys, size, _ = KINDS[kind]
        if phys < 3: kind = "int" if phys == 1 else "long"
        elif phys == 7: return P.shared(v) if encoding == 7 else P.split(b"".join(v), size) if encoding == 9 else b"".join(v)
        else: return {0: P.texts, 7: P.shared, 6: lambda t: P.deltas([len(x) for x in t], 4) + b"".join(t)}[encoding](v)
    if kind == "flag": return P.bits([int(x) for x in v], 1)
    if kind == "text":
        raw = [x.encode() for x in v]
        return {0: P.texts, 7: P.shared, 6: lambda t: P.deltas([len(x) for x in t], 4) + b"".join(t)}[encoding](raw)
    raw = P.S.pack(f"<{len(v)}{dict(int='i', long='q', real='d')[kind]}", *v)
    return P.deltas(v, 4 if kind == "int" else 8) if encoding == 5 else P.split(raw, 8 if kind != "int" else 4) if encoding == 9 else raw

def write(path, R, cols, n, groups=1):
    """The columns, whose leaves hold what was found in each group of rows."""
    out, blocks, schema = b"PAR1", [], [struct((4, "bytes", b"schema"), (5, "i32", len(cols)))]
    def tell(p):
        schema.append(struct((1, "i32", (KINDS[p.leaf][0] if p.leaf in KINDS else PHYS[p.leaf]) if p.leaf else None), (2, "i32", KINDS[p.leaf][1] if p.leaf in KINDS else None), (3, "i32", p.rep), (4, "bytes", p.name.encode()), (5, "i32", len(p.kids) or None), *p.note))
        for k in p.kids: tell(k)
    def paths(p, at): return [at + [p.name]] if p.leaf else [x for k in p.kids for x in paths(k, at + [p.name])]
    for c in cols: tell(c)
    for g, count in enumerate(n):
        chunks = []
        for c in cols:
            for leaf, way in zip(c.leaves(), paths(c, [])):
                found = leaf.found[g]
                v2 = R.random() < 0.5
                # A row may go on in the next page of the older kind, but not in the newer one.
                spots = [i for i in range(1, len(found)) if not v2 or found[i][0] == 0]
                cuts = [0] + sorted(R.sample(spots, min(len(spots), R.randrange(4)))) + [len(found)]
                pages, used = [], {3}
                values = sorted({x[2] for x in found if x[1] == leaf.d})
                shared = leaf.leaf != "flag" and values and R.random() < 0.4
                at = len(out)
                if shared:
                    pages.append(P.page(encode(R, leaf.leaf, values, 0), len(values), 0, is_dict=True))
                    code = {v: i for i, v in enumerate(values)}; width = max(1, (len(values) - 1).bit_length())
                for a, b in zip(cuts, cuts[1:]):
                    part = found[a:b]; vals = [x[2] for x in part if x[1] == leaf.d]
                    if shared: enc = 8; body = bytes([width]) + P.runs([code[v] for v in vals], width)
                    else: enc = R.choice({"flag": [0], "text": [0, 6, 7], "int": [0, 5, 9], "long": [0, 5, 9], "real": [0, 9]}.get(leaf.leaf) or {1: [0, 5, 9], 2: [0, 5, 9], 6: [0, 6, 7], 7: [0, 7]}[KINDS[leaf.leaf][0]]); body = encode(R, leaf.leaf, vals, enc)
                    used.add(enc)
                    reps = P.runs([x[0] for x in part], leaf.r.bit_length()) if leaf.r else b""
                    defs = P.runs([x[1] for x in part], leaf.d.bit_length()) if leaf.d else b""
                    if v2: head = (8, "struct", struct((1, "i32", len(part)), (2, "i32", len(part) - len(vals)), (3, "i32", sum(x[0] == 0 for x in part)), (4, "i32", enc), (5, "i32", len(defs)), (6, "i32", len(reps)), (7, "bool", False)))
                    else:
                        head = (5, "struct", struct((1, "i32", len(part)), (2, "i32", enc), (3, "i32", 3), (4, "i32", 3)))
                        reps, defs = [P.S.pack("<I", len(x)) + x if m else b"" for x, m in ((reps, leaf.r), (defs, leaf.d))]
                    body = reps + defs + body
                    pages.append(struct((1, "i32", 3 if v2 else 0), (2, "i32", len(body)), (3, "i32", len(body)), head) + body)
                raw = b"".join(pages); out += raw
                meta = struct((1, "i32", KINDS[leaf.leaf][0] if leaf.leaf in KINDS else PHYS[leaf.leaf]), (2, "list", (5, [P.zig(e) for e in sorted(used)])), (3, "list", (8, [num(len(x)) + x.encode() for x in way])), (4, "i32", 0), (5, "i64", len(found)),
                    (6, "i64", len(raw)), (7, "i64", len(raw)), (9, "i64", at + (len(pages[0]) if shared else 0)), (11, "i64", at if shared else None))
                chunks.append(struct((2, "i64", 0), (3, "struct", meta)))
        blocks.append(struct((1, "list", (12, chunks)), (2, "i64", len(out)), (3, "i64", count)))
    foot = struct((1, "i32", 1), (2, "list", (12, schema)), (3, "i64", sum(n)), (4, "list", (12, blocks)))
    pathlib.Path(path).write_bytes(out + foot + P.S.pack("<I", len(foot)) + b"PAR1")

# What is not a number or text by itself: how it is stored, its size, and what the schema says about it.
KINDS = {"blob": (6, None, []), "bytes": (7, 5, []), "enum": (6, None, [(6, "i32", 4)]), "uuid": (7, 16, [(10, "struct", struct((14, "struct", struct())))]), "half": (7, 2, [(10, "struct", struct((15, "struct", struct())))]),
         "gap": (7, 12, [(6, "i32", 21)]), "millis": (1, None, [(6, "i32", 7)]), "micros": (2, None, [(6, "i32", 8)]), "zoned ms": (2, None, [(6, "i32", 9)]), "zoned us": (2, None, [(6, "i32", 10)])}
for n, unit in ((1, "ms"), (2, "us"), (3, "ns")):
    which = struct((n, "struct", struct()))
    KINDS[f"clock {unit}"] = (1 if n == 1 else 2, None, [(10, "struct", struct((7, "struct", struct((1, "bool", False), (2, "struct", which)))))])
    for zoned in (True, False): KINDS[f"{'zoned' if zoned else 'plain'} {unit}, new"] = (2, None, [(10, "struct", struct((8, "struct", struct((1, "bool", zoned), (2, "struct", which)))))])

def kinds(x):
    tmp, seed = x
    R = random.Random(seed)
    path, back = f"{tmp}/kinds{seed}.parquet", f"{tmp}/kinds{seed}-back.parquet"
    def make(kind):
        phys, size, _ = KINDS[kind]
        if kind == "enum": return R.choice([b"a", b"bc"])
        if kind == "half": return R.randrange(0x7c00).to_bytes(2, "little")
        if kind == "gap": return P.S.pack("<III", *R.choice([(1, 2, 3), (R.randrange(99), R.randrange(99), R.randrange(86400000)), (0, 0, 0)]))
        if phys == 6: return R.randbytes(R.randrange(20))
        if phys == 7: return R.randbytes(size) if R.random() < 0.8 else b"\xff" * size
        clock = {"ms": 1000, "us": 1000000, "ns": 1000000000}["ms" if "ms" in kind or kind == "millis" else "ns" if "ns" in kind else "us"]
        by = 1000 if "ns" in kind else 1
        if kind in ("millis", "micros") or "clock" in kind: return R.choice([0, 86400 * clock - by, R.randrange(86400 * clock) // by * by])
        return R.choice([0, -by, R.randrange(-4 * 10**9 * clock, 4 * 10**9 * clock) // by * by])
    n, cols = [1, 40, 3000][seed % 3], []
    for i, (kind, (phys, size, note)) in enumerate(KINDS.items()):
        c = Part(f"c{i}", R.choice([0, 1]), leaf=kind, note=note)
        levels(c, 0, 0)
        few = [make(kind) for _ in range(5)] if R.random() < 0.4 else None
        c.found = [[(0, c.d, R.choice(few) if few else make(kind)) if c.rep == 0 or R.random() < 0.8 else (0, 0, None) for _ in range(n)]]
        cols.append(c)
    write(path, R, cols, [n])
    must([cmp.DUCK, "-c", f"copy (from '{path}') to '{back}'"])
    ask = lambda f: f"select {', '.join(c.name + ('::double' if c.leaf == 'half' else '') for c in cols)}, {', '.join(f'typeof({c.name})' for c in cols)} from '{f}'"
    # DuckDB has a type for a UUID, and others for times with nanoseconds.
    alike = lambda text: re.sub(r"\bUUID\b", "VARCHAR", re.sub(r"\b(TIME|TIMESTAMP)_(NS|MS|S)\b", r"\1", re.sub(r"\bFLOAT\b", "DOUBLE", text.replace("TIMESTAMPTZ_NS", "TIMESTAMP WITH TIME ZONE"))))
    want, got = cmp.rows(alike(must(DUCK + [ask(path)]))), []
    for cmd, f in (([cmp.DUCK, "-csv", "-c"], path), (DUCK, back), ([cmp.DUCK, "-csv", "-c"], back)):
        d = cmp.differ(cmp.rows(alike(must(cmd + [ask(f)]))), want, True)
        if d: print(f"FAIL kinds {seed}, {cmd[0]} on {f}: {d}", flush=True)
        got.append(not d)
    return got

def tree(path, seed, rows):
    """Writes a file and returns, for each column, its values as they print and whether DuckDB shows them otherwise."""
    R = random.Random(seed)
    drawn = [draw(R, f"c{i}", R.choice([1, 2, 3, 4])) for i in range(4)]
    n = [rows, R.randrange(rows + 1)] if R.random() < 0.4 else [rows]
    texts = [[] for _ in drawn]
    for c, t in zip(drawn, texts):
        levels(c[0], 0, 0)
        whole = {id(x): [] for x in c[0].leaves()}
        for count in n:
            for x in c[0].leaves(): x.found = []
            for _ in range(count):
                v = c[1]()
                t.append(v[1] if v else "")
                put(c[0], v and v[0], 0, 0)
            for x in c[0].leaves(): whole[id(x)].append(x.found)
        for x in c[0].leaves(): x.found = whole[id(x)]
    write(path, R, [c[0] for c in drawn], n)
    return [(c[0].name, t, c[2]) for c, t in zip(drawn, texts)]

def trees(x):
    tmp, seed = x
    path, back = f"{tmp}/tree{seed}.parquet", f"{tmp}/tree{seed}-back.parquet"
    got = []
    cols = tree(path, seed, [0, 1, 3, 20, 200, 2500][seed % 6])
    must([cmp.DUCK, "-c", f"copy (from '{path}') to '{back}'"])
    refused = subprocess.run(DUCK + [f"select 1 from '{path}'"], capture_output=True).returncode != 0
    for name, want, unlike in cols:
        want = [[t] for t in want]
        for cmd, f in ((DUCK, path), ([cmp.DUCK, "-csv", "-c"], path), (DUCK, back), ([cmp.DUCK, "-csv", "-c"], back)):
            # DuckDB refuses some maps, only knows the older mark for a list or a map, and takes a struct with one field out of a
            # list even where the format wants it kept. Our copy has plain lists.
            if cmd is DUCK and f == path and (unlike or refused): continue
            have = cmp.rows(must(cmd + [f"select {name} from '{f}'"]))
            d = cmp.differ(have, [[name]] + want if len(have) > len(want) else want, True)
            if d: print(f"FAIL tree {seed}, {name}, {cmd[0]} on {f}: {d}", flush=True)
            got.append(not d)
    return got

if __name__ == "__main__":
    part = args[0] if args else ""
    count, seed = [int(x) for x in args[1:3]] if part == "damage" and len(args) > 2 else (900, 1)
    start = int(args[1]) if part in ("trees", "kinds") and len(args) > 1 else 0
    with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(4) as pool:
        def tell(got, what): print(f"{sum(got)} of {len(got)} {what}", flush=True); return sum(got) == len(got)
        ok = True
        if part in ("", "copies"):
            both = list(pool.map(one, files(tmp)))
            ok &= tell([x for r in both for x in r[0]], "queries on DuckDB's nested files match")
            ok &= tell([x for r in both for x in r[1]], "queries on our copies match, read here and by DuckDB")
        if part in ("", "made"): ok &= tell([x for r in pool.map(made, [(k, tmp) for k in range(len(MADE))]) for x in r], "written results match")
        if part in ("", "kinds"): ok &= tell([x for r in pool.map(kinds, [(tmp, start + k) for k in range(24)]) for x in r], "files with every kind of value match")
        if part in ("", "trees"): ok &= tell([x for r in pool.map(trees, [(tmp, start + k) for k in range(90)]) for x in r], "columns laid out as others do it match")
        if part not in ("", "damage"): sys.exit(not ok)
        small = [f"{tmp}/small{k}.parquet" for k in range(24)]
        for k in range(4): must(["duckdb", "-no-agent", "-c", f"copy ({ROWS.format(n=60)}) to '{small[k]}' (format parquet, codec {['uncompressed', 'snappy'][k % 2]}, parquet_version {['v1', 'v2'][k // 2]})"])
        for k in range(4, 24): tree(small[k], 7000 + seed * 100 + k, 25)
        got = list(pool.map(P.damage, [(small[k % len(small)], seed * 1000003 + k) for k in range(count)]))
        print(f"{len(got)} damaged files: {got.count('refused')} refused, {got.count('read')} still readable, {got.count('bad')} crashed or hung")
        sys.exit(not ok or "bad" in got)
