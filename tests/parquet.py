#!/usr/bin/env python3
"""Parquet files written by DuckDB read the same here, ours read the same there, and damaged ones are refused.

parquet.py                        everything
parquet.py copies|made|hand       one part of it
parquet.py damage COUNT SEED      a longer round of damaged files
"""
import pathlib, random, re, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
sys.argv, args = [sys.argv[0], "none"], sys.argv[1:]
import importlib.util
spec = importlib.util.spec_from_file_location("compare", pathlib.Path(__file__).with_name("compare.py"))
cmp = importlib.util.module_from_spec(spec); spec.loader.exec_module(cmp)

# Every type, with nulls, repeated and unique texts, and long runs.
ROWS = """select range as id, case when range % 7 = 3 then null else range % 100 end::{int} as i, (range * 7919 % 10007 - 5000)::{small} as j,
  case when range % 5 = 1 then null else (range % 40) / 8.0 end::{float} as f, range % 3 = 0 as b, case when range % 11 = 2 then null else range % 50 < 25 end as bn,
  case when range % 13 = 5 then null when range % 13 = 6 then '' else 'k' || (range % 17) end as s, 'row ' || range || repeat('é', (range % 5)::int) as u,
  case when range % 9 = 4 then null else 'v' || (range * 31 % 5000) end as m,
  date '2020-01-01' + (range * 13 % 900)::int as d, timestamp '1969-12-31 23:59:58.5' + to_seconds(range * 977) as t,
  case when range % 6 = 0 then null else ((range * 7873 % 2000000 - 700000) / 100.0) end::decimal({dec}) as m1, (range % 2001 - 1000)::decimal(5,1) as m2,
  null::varchar as n1, null::bigint as n2 from range({n})"""
QUERIES = ["select * from {f} order by id",
  "select count(*), sum(i), sum(j), sum(f), min(s), max(u), min(d), max(t), sum(m1), avg(m2), count(n1), count(n2), count(distinct m) from {f}",
  "select s, count(*), sum(m1), min(u) from {f} where id > {half} and i < 50 group by s order by s nulls last",
  "select id, u from {f} where id = {half}", "select count(*) from {f} where d >= date '2022-01-01' and m2 > 0.5", "select count(*) from {f} where t < timestamp '1970-01-01'",
  "select a.id, b.m from {f} a join {f} b on a.id = b.i where a.id < 60 order by a.id, b.id limit 50", "select count(*) from {f} where bn or b", "select count(*) from {f}"]

def files(tmp):
    R = random.Random(5)
    ints, smalls = ["bigint", "integer", "ubigint"], ["bigint", "integer", "smallint"]
    k = 0
    for version in ("v1", "v2"):
        for codec in ("uncompressed", "snappy", "gzip", "zstd", "lz4_raw"):
            for n, group in ((1, 2048), (3000, 122880), (50000, 5000)):
                rows = ROWS.format(int=R.choice(ints + ["uinteger", "utinyint"]), small=R.choice(smalls), float="double", dec=R.choice(["12,2", "9,2", "18,4", "25,3", "38,17"]), n=n)
                k += 1
                yield f"{tmp}/{k}.parquet", rows, n, f"codec {codec}, parquet_version {version}, row_group_size {group}" + R.choice(["", ", dictionary_size_limit 100", ", dictionary_size_limit 1"]), f"{version} {codec} {n}"

def must(cmd):
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    assert p.returncode == 0, (cmd[-1][:300], p.stderr)
    return p.stdout

def same(name, q, a, b, exact=False):
    d = cmp.differ(cmp.rows(must([cmp.DUCK, "-csv", "-c", q.format(f=f"'{a}'")])), cmp.rows(must(["duckdb", "-no-agent", "-csv", "-nullvalue", "", "-c", q.format(f=f"'{b}'")])), "order by" in q, exact)
    if d: print(f"FAIL {name}: {d}\n     {q}", flush=True)
    return not d

def one(x):
    path, rows, n, options, name = x
    must(["duckdb", "-no-agent", "-c", f"copy ({rows}) to '{path}' (format parquet, {options})"])
    ours = path.replace(".parquet", "-ours.parquet")
    must([cmp.DUCK, "-c", f"copy (select * from '{path}') to '{ours}'"])
    queries = [q.replace("{half}", str(n // 2)) for q in QUERIES]
    return [same(f"{name} [{options}]", q, path, path) for q in queries], [same(f"our copy of {name}", q, ours, path) for q in queries] + [theirs(f"our copy of {name}", q, ours, path) for q in queries]

def theirs(name, q, ours, path):
    a, b = [cmp.rows(must(["duckdb", "-no-agent", "-csv", "-nullvalue", "", "-c", q.format(f=f"'{f}'")])) for f in (ours, path)]
    d = cmp.differ(a, b, "order by" in q, False)
    if d: print(f"FAIL DuckDB on {name}: {d}\n     {q}", flush=True)
    return not d

# Results written here, which DuckDB must read as it computes them itself.
MADE = ["select range i, 'x' || range % 9 s from range(5) where range > 9", "select null::bigint a, null::varchar b, null::double c, null::boolean d, null::date e, null::decimal(5,2) f from range(3000)",
  "select range i, case range % 6 when 0 then -0.0 when 1 then 'nan'::double when 2 then 'inf'::double when 3 then '-inf'::double when 4 then 1e-300 else 0.1 end f from range(1000)",
  "select range i, ((range - 500) * 900719925474099)::decimal(38,1) w, case when range % 9 = 0 then null else ((range - 500)::decimal(6,0) * 170141183460469231731687303715884.10)::decimal(38,2) end x, case when range < 500 then range else -12345678901234567890123456789 end::decimal(29,0) y, ((range - 500) / 8.0)::decimal(9,3) n, ((range - 500) * 77777777)::decimal(18,0) m from range(1000)",
  "select range i, 'text ' || range * 7919 % 100003 u, 'k' || range % 40000 k, range % 7 = 0 b, case when range % 5000 < 4000 then 1 else range end r from range(300000)",
  "select range i, repeat('ab', range::int * 40) long from range(300)", "select 9223372036854775807 a, -9223372036854775807 - 1 b, date '0001-01-01' c, date '9999-12-31' d, timestamp '1900-02-28 01:02:03.456789' e",
  "select range i, case when range % 1000 < 992 then null else range end n, case when range % 16 < 8 then range end g from range(20000)"]

def made(x):
    k, tmp = x
    path, back, copy = [f"{tmp}/made{k}{e}" for e in (".parquet", "-back.parquet", "-copy.parquet")]
    must([cmp.DUCK, "-c", f"copy ({MADE[k]}) to '{path}'"])
    must([cmp.DUCK, "-c", f"create table t as from '{path}'; copy t to '{back}' (format parquet); create table u as select * from t where 1 = 0; copy u from '{back}'; copy u to '{copy}'"])
    want = cmp.rows(must(["duckdb", "-no-agent", "-csv", "-nullvalue", "", "-c", MADE[k]]))
    got = []
    for f in (path, back, copy):
        for cmd in (["duckdb", "-no-agent", "-csv", "-nullvalue", ""], [cmp.DUCK, "-csv"]):
            d = cmp.differ(cmp.rows(must(cmd + ["-c", f"select * from '{f}' order by 1"])), want, True, False)
            if d: print(f"FAIL {cmd[0]} on {f}: {d}\n     {MADE[k]}", flush=True)
            got.append(not d)
    return got

# A small writer for what DuckDB's never uses: older types, other encodings, required columns, mixed pages.
def num(v):
    out = b""
    while v > 127: out += bytes([v & 127 | 128]); v >>= 7
    return out + bytes([v])
def zig(v): return num(v * 2 if v >= 0 else -v * 2 - 1)
def struct(*fields):
    """Fields are (id, kind, value): an int, bytes, a bool, a list of (kind, bytes), or an encoded struct."""
    out, last = b"", 0
    for i, kind, v in fields:
        if v is None: continue
        if kind == "bool": out += bytes([(i - last) << 4 | (1 if v else 2)])
        elif kind in ("i32", "i64"): out += bytes([(i - last) << 4 | (5 if kind == "i32" else 6)]) + zig(v)
        elif kind == "bytes": out += bytes([(i - last) << 4 | 8]) + num(len(v)) + v
        elif kind == "struct": out += bytes([(i - last) << 4 | 12]) + v
        else: out += bytes([(i - last) << 4 | 9]) + (bytes([len(v[1]) << 4 | v[0]]) if len(v[1]) < 15 else bytes([240 | v[0]]) + num(len(v[1]))) + b"".join(v[1])
        last = i
    return out + b"\0"

def bits(values, width):
    whole = sum(v << (i * width) for i, v in enumerate(values))
    return whole.to_bytes((len(values) * width + 7) // 8, "little")
def runs(values, width):
    """Repeats as runs, the rest packed in eights."""
    out, i = b"", 0
    while i < len(values):
        j = i
        while j < len(values) and values[j] == values[i]: j += 1
        if j - i >= 8 or len(values) - i < 8: out += num((j - i) << 1) + values[i].to_bytes((width + 7) // 8, "little"); i = j
        else: out += num(3) + bits(values[i:i + 8], width); i += 8
    return out
def deltas(values, size=8, block=128, minis=4):
    out = num(block) + num(minis) + num(len(values)) + zig(values[0] if values else 0)
    wrap = lambda v: (v + (1 << (size * 8 - 1))) % (1 << size * 8) - (1 << (size * 8 - 1))
    d = [wrap(b - a) for a, b in zip(values, values[1:])]
    each = block // minis
    for k in range(0, len(d), block):
        part = d[k:k + block]; low = min(part); up = [(v - low) % (1 << size * 8) for v in part]
        mini = [up[m:m + each] for m in range(0, block, each)]
        widths = [max(v).bit_length() if v else 0 for v in mini]
        out += zig(low) + bytes(widths) + b"".join(bits(v + [0] * (each - len(v)), w) for v, w in zip(mini, widths) if v)
    return out
import struct as S
def split(raw, size): return b"".join(raw[k::size] for k in range(size))
def texts(v): return b"".join(S.pack("<I", len(x)) + x for x in v)
def shared(v):
    pre, prev = [], b""
    for x in v:
        k = 0
        while k < min(len(x), len(prev)) and x[k] == prev[k]: k += 1
        pre.append(k); prev = x
    rest = [x[k:] for x, k in zip(v, pre)]
    return deltas(pre, 4) + deltas([len(x) for x in rest], 4) + b"".join(rest)

def page(body, n, encoding, present=None, v2=False, is_dict=False):
    """present: None in a required column, else the rows that have a value."""
    if is_dict: head = (7, "struct", struct((1, "i32", n), (2, "i32", 0)))
    elif v2:
        lv = runs(present, 1) if present else b""
        head = (8, "struct", struct((1, "i32", n), (2, "i32", n - sum(present) if present else 0), (3, "i32", n), (4, "i32", encoding), (5, "i32", len(lv)), (6, "i32", 0), (7, "bool", False)))
        body = lv + body
    else:
        head = (5, "struct", struct((1, "i32", n), (2, "i32", encoding), (3, "i32", 3), (4, "i32", 3)))
        if present: lv = runs(present, 1); body = S.pack("<I", len(lv)) + lv + body
    return struct((1, "i32", 2 if is_dict else 3 if v2 else 0), (2, "i32", len(body)), (3, "i32", len(body)), head) + body

def build(path, n, cols):
    """cols: name, physical type, schema fields after the name, optional?, pages, encodings, the first page is a dictionary?, type length."""
    out, chunks = b"PAR1", []
    schema = [struct((4, "bytes", b"schema"), (5, "i32", len(cols)))]
    for name, phys, extra, optional, pages, encodings, has_dict, size in cols:
        schema.append(struct((1, "i32", phys), (2, "i32", size), (3, "i32", int(optional)), (4, "bytes", name.encode()), *extra))
        at, raw = len(out), b"".join(pages)
        out += raw
        meta = struct((1, "i32", phys), (2, "list", (5, [zig(e) for e in encodings])), (3, "list", (8, [num(len(name)) + name.encode()])), (4, "i32", 0), (5, "i64", n), (6, "i64", len(raw)), (7, "i64", len(raw)),
            (9, "i64", at + (len(pages[0]) if has_dict else 0)), (11, "i64", at if has_dict else None))
        chunks.append(struct((2, "i64", 0), (3, "struct", meta)))
    foot = struct((1, "i32", 1), (2, "list", (12, schema)), (3, "i64", n), (4, "list", (12, [struct((1, "list", (12, chunks)), (2, "i64", len(out)), (3, "i64", n))])))
    pathlib.Path(path).write_bytes(out + foot + S.pack("<I", len(foot)) + b"PAR1")

def handmade(path, seed, n):
    R = random.Random(seed)
    cols, cut = [], n // 3
    def add(name, phys, extra, values, encode, encoding, size=None, head=b""):
        """Three times: required, optional with nulls in version 1 pages, and in version 2 pages; two pages each."""
        for kind in (0, 1, 2):
            draw = random.Random(f"{seed} {len(name)} {kind}")
            has = [int(draw.random() < 0.7) for _ in range(n)] if kind else [1] * n
            pages = [page(encode([v for v, h in zip(values[a:b], has[a:b]) if h]), b - a, encoding, has[a:b] if kind else None, kind == 2) for a, b in ((0, cut), (cut, n)) if b > a]
            cols.append((f"{name}{kind}", phys, extra, kind > 0, pages, [encoding, 3], False, size))
    words = [f"{R.choice(['apple', 'apricot', 'banana', ''])}{R.choice(['', 'é', R.randrange(1000)])}".encode() for _ in range(n)]
    ints = [R.randrange(-2**31, 2**31) for _ in range(n)]
    near = [R.randrange(-50, 1000) for _ in range(n)]
    longs = [R.randrange(-2**63, 2**63) for _ in range(n)]
    reals = [R.randrange(-4000, 4000) / 8 for _ in range(n)]
    utf8, date, micros, millis = [(6, "i32", 0)], [(6, "i32", 6)], [(6, "i32", 10)], [(6, "i32", 9)]
    dec = lambda s, w: [(6, "i32", 5), (7, "i32", s), (8, "i32", w)]
    pack = lambda f: lambda v: S.pack(f"<{len(v)}{f}", *v)
    big = lambda size: lambda v: b"".join(x.to_bytes(size, "big", signed=True) for x in v)
    add("shared", 6, utf8, words, shared, 7)
    add("lengths", 6, utf8, words, lambda v: deltas([len(x) for x in v], 4) + b"".join(v), 6)
    flags = [int(x) for x in [R.random() < 0.9 for _ in range(n)]]
    add("flag", 0, [], flags, lambda v: S.pack("<I", len(runs(v, 1))) + runs(v, 1), 3)
    add("bits", 0, [], flags, lambda v: bits(v, 1), 0)
    add("di", 1, [], ints, lambda v: deltas(v, 4), 5)
    add("near", 1, date, near, lambda v: deltas(v, 4, 256, 8), 5)
    add("dl", 2, [], longs, deltas, 5)
    add("si", 1, [], ints, lambda v: split(pack("i")(v), 4), 9)
    add("sl", 2, micros, [x // 2**14 for x in longs], lambda v: split(pack("q")(v), 8), 9)
    add("sf", 4, [], reals, lambda v: split(pack("f")(v), 4), 9)
    add("sd", 5, [], reals, lambda v: split(pack("d")(v), 8), 9)
    add("sx", 7, dec(2, 11), [x * 7 for x in ints], lambda v: split(big(5)(v), 5), 9, 5)
    add("tx", 7, dec(2, 11), [x * 7 for x in ints], big(5), 0, 5)
    add("f32", 4, [], reals, pack("f"), 0)
    add("ms", 2, millis, [x // 2**22 for x in longs], pack("q"), 0)
    add("i96", 3, [], [(R.randrange(86400 * 10**6) * 1000, R.randrange(2400000, 2480000)) for _ in range(n)], lambda v: b"".join(S.pack("<qI", *x) for x in v), 0)
    add("bd", 6, dec(3, 18), [x // 2**5 for x in longs], lambda v: texts([x.to_bytes(max(1, x.bit_length() // 8 + 1), "big", signed=True) for x in v]), 0)
    add("fx", 7, dec(1, 6), near, big(3), 0, 3)
    for k, (bitsize, conv) in enumerate([(8, 11), (16, 12), (32, 13), (8, 15), (16, 16), (32, 17)]):
        lo, hi = (0, 2**bitsize) if conv < 15 else (-2**(bitsize - 1), 2**(bitsize - 1))
        add(f"c{conv}_", 1, [(6, "i32", conv)], [R.randrange(lo, hi) for _ in range(n)], lambda v: b"".join(S.pack("<I", x % 2**32) for x in v), 0)
    # A dictionary that was given up half way, as other writers do.
    kinds = sorted(set(words[:cut])); code = {w: i for i, w in enumerate(kinds)}; width = max(1, (len(kinds) - 1).bit_length()) if kinds else 1
    if cut:
        cols.append(("mixed", 6, utf8, False, [page(texts(kinds), len(kinds), 0, is_dict=True), page(bytes([width]) + runs([code[w] for w in words[:cut]], width), cut, 8), page(texts(words[cut:]), n - cut, 0)], [0, 3, 8], True, None))
        cols.append(("mixed2", 6, utf8, False, [page(texts(kinds), len(kinds), 0, is_dict=True), page(bytes([width]) + runs([code[w] for w in words[:cut]], width), cut, 2), page(shared(words[cut:]), n - cut, 7, v2=True)], [0, 3, 2, 7], True, None))
    build(path, n, cols)
    return [c[0] for c in cols]

def hand(x):
    tmp, seed, n = x
    path = f"{tmp}/hand{seed}.parquet"
    got = []
    for c in handmade(path, seed, n):
        mine = cmp.rows(must([cmp.DUCK, "-csv", "-c", f"select {c} from '{path}'"]))
        # DuckDB cannot read decimals split into byte streams, so it reads the same ones in plain form.
        d = cmp.differ(mine, cmp.rows(must(["duckdb", "-no-agent", "-csv", "-nullvalue", "", "-c", f"select {c.replace('sx', 'tx')} from '{path}'"])), True)
        if d: print(f"FAIL hand-made {seed}, {n} rows, {c}: {d}", flush=True)
        got.append(not d)
    return got

# Damage: any answer or a plain error will do, but no crash and no hang.
def damage(x):
    path, seed = x
    R = random.Random(seed)
    d = bytearray(pathlib.Path(path).read_bytes())
    way, foot = R.randrange(6), len(d) - 8 - int.from_bytes(d[-8:-4], "little")
    if way == 0: d = d[:R.randrange(len(d))]
    elif way == 1: a = R.randrange(len(d)); del d[a:a + R.randrange(1, 40)]
    else:
        for _ in range(R.choice([1, 1, 2, 5])):
            a = R.randrange(max(foot, 0), len(d)) if way < 4 else R.randrange(len(d))
            d[a] = R.choice([0, 255, 128, 127, d[a] ^ (1 << R.randrange(8)), R.randrange(256)])
    bad = f"{path}.{seed}.bad.parquet"
    pathlib.Path(bad).write_bytes(d)
    try: p = subprocess.run([cmp.DUCK, "-csv", "-c", f"select * from '{bad}'"], capture_output=True, timeout=20)
    except subprocess.TimeoutExpired: print(f"FAIL damage {path} {seed}: hangs"); return "bad"
    # An error has a message of its own; anything else is a crash.
    if p.returncode == 0: pathlib.Path(bad).unlink(); return "read"
    if p.returncode == 1 and re.match(rb"[A-Z][A-Za-z]+( [A-Za-z]+)*: ", p.stderr) and b"panic" not in p.stderr.lower(): pathlib.Path(bad).unlink(); return "refused"
    print(f"FAIL damage {path} {seed}: exit {p.returncode}: {p.stderr[:300]}", flush=True)
    return "bad"

if __name__ == "__main__":
    part = args[0] if args else ""
    count, seed = [int(x) for x in args[1:3]] or (600, 1)
    with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(4) as pool:
        def tell(got, what): print(f"{sum(got)} of {len(got)} {what}", flush=True); return sum(got) == len(got)
        ok = True
        if part in ("", "copies"):
            both = list(pool.map(one, files(tmp)))
            ok &= tell([x for r in both for x in r[0]], "queries on DuckDB's files match")
            ok &= tell([x for r in both for x in r[1]], "queries on our copies match, read here and by DuckDB")
        if part in ("", "made"): ok &= tell([x for r in pool.map(made, [(k, tmp) for k in range(len(MADE))]) for x in r], "written results match, after COPY and CREATE TABLE too")
        if part in ("", "hand"): ok &= tell([x for r in pool.map(hand, [(tmp, k, n) for k, n in enumerate([0, 1, 2, 7, 40, 129, 700, 5000])]) for x in r], "hand-made columns match")
        if part not in ("", "damage"): sys.exit(not ok)
        small = []
        for k, (codec, version) in enumerate([("uncompressed", "v1"), ("snappy", "v2"), ("gzip", "v1"), ("zstd", "v2"), ("lz4_raw", "v1")]):
            small.append(f"{tmp}/small{k}.parquet")
            must(["duckdb", "-no-agent", "-c", f"copy ({ROWS.format(int='bigint', small='integer', float='double', dec='25,3', n=200)}) to '{small[-1]}' (format parquet, codec {codec}, parquet_version {version})"])
        for k in range(3): small.append(f"{tmp}/hs{k}.parquet"); handmade(small[-1], 90 + k, 60)
        got = list(pool.map(damage, [(small[k % len(small)], seed * 1000003 + k) for k in range(count)]))
        print(f"{len(got)} damaged files: {got.count('refused')} refused, {got.count('read')} still readable, {got.count('bad')} crashed or hung")
        sys.exit(not ok or "bad" in got)
