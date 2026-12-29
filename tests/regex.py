#!/usr/bin/env python3
"""Regular expressions against DuckDB: random patterns over random texts, as constants and as columns, with every option.

python3 tests/regex.py [PATTERNS] [SEED]"""
import json, pathlib, random, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
ROOT = pathlib.Path(__file__).resolve().parent.parent
N = int(sys.argv[1]) if len(sys.argv) > 1 else 3000
rng = random.Random(int(sys.argv[2]) if len(sys.argv) > 2 else 1)
OURS = str(ROOT / "bin/bloodyduck")

ATOMS = ["a", "b", "c", "ab", "B", "k", "s", "é", "É", "ß", "🦆", "α", "Σ", " ", "_", "1", "-", ".", ".", r"\.", r"\d", r"\D", r"\w", r"\W", r"\s", r"\S", r"\pL", r"\p{Lu}", r"\P{Ll}",
         r"\p{Greek}", r"\p{^Latin}", r"\n", r"\x41", r"\x{e9}", r"\141", r"\Qa.b\E", "^", "$", r"\b", r"\B", r"\A", r"\z", "", "{", "}", "]", "a{", "a{,2}", "é{2}"]
CLASS = ["a", "b", "a-c", "A-Z", "0-9", "é", "à-ü", "α-ω", "🦀-🦉", r"\d", r"\w", r"\s", r"\W", r"\pL", r"\p{Lu}", r"\]", "-", "^", "[:alpha:]", "[:^digit:]", "[:space:]", r"\n", "_", ".", "k", "K", "s"]
ODD = ["(", ")", "*", "+", "[", "\\", "**", "{2}", "(?", "(?=a)", "(?<n>a)", "[z-a]", r"\8", r"\p{No}", r"\p{Nope}", "[[:no:]]", "a{3,2}", "a{1001}", "(a{50}){50}", "(?P<n>a)", "(?P<n", "(?x)", "a*??", "|*", r"\x{zz}", "[]", "[^]"]

def pattern(depth=0):
    kind = rng.random()
    if depth > 3 or kind < 0.3: return rng.choice(ATOMS)
    if kind < 0.4: return "[" + rng.choice(["", "", "^"]) + "".join(rng.choice(CLASS) for _ in range(rng.randint(1, 3))) + "]"
    if kind < 0.65: return "".join(pattern(depth + 1) for _ in range(rng.randint(2, 4)))
    if kind < 0.75: return "(?:" * (g := rng.random() < 0.5) + "|".join(pattern(depth + 1) for _ in range(rng.randint(2, 3))) + ")" * g
    if kind < 0.85: return "(" + pattern(depth + 1) + ")"
    if kind < 0.87: return "(?" + rng.choice(["i", "s", "m", "U", "-i", "im", "i-s", "sm"]) + rng.choice([")", ":" + pattern(depth + 1) + ")"])
    if kind < 0.88: return rng.choice(ODD)
    inner = pattern(depth + 1)
    if len(inner) > 1: inner = rng.choice(["(", "(?:"]) + inner + ")"
    return inner + rng.choice(["*", "+", "?", "{2}", "{0,2}", "{1,}", "{0}", "{2,3}", "*", "+"]) + rng.choice(["", "", "?"])

def text():
    if rng.random() < 0.03: return ""
    return "".join(rng.choice("aaabbbcABkKsſSéÉßẞ🦆αΣσς _1- .\n\n]{}K") for _ in range(rng.choice([1, 3, 6, 12, 40])))

def quote(s): return "'" + s.replace("'", "''") + "'"
def duck(sql):
    r = subprocess.run(["duckdb", "-no-agent", "-json", "-c", sql], capture_output=True, text=True)
    if r.returncode: sys.exit("DuckDB: " + r.stderr[:500])
    return json.loads(r.stdout or "[]")
def ours(script):
    r = subprocess.run([OURS, "-json"], input=script, capture_output=True, text=True, timeout=300)
    if r.returncode < 0: return None, f"killed by signal {-r.returncode}"
    return r.stdout, r.stderr

pats = sorted({pattern() for _ in range(N)}); rng.shuffle(pats)
problems = []
with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(6) as pool:
    # Which patterns are refused at all.
    good = [r["ok"] for r in duck("select try(regexp_matches('a', p)) is not null as ok from (values " + ",".join(f"({i},{quote(p)})" for i, p in enumerate(pats)) + ") t(i, p) order by i")]
    bad = [p for p, g in zip(pats, good) if not g]
    pats = [p for p, g in zip(pats, good) if g]
    for p, r in zip(bad, pool.map(lambda p: subprocess.run([OURS, "-c", f"select regexp_matches('a', {quote(p)})"], capture_output=True, text=True), bad)):
        if r.returncode != 1 or "Error" not in r.stderr: problems.append(("refused by DuckDB", p, (r.stdout or r.stderr)[:200]))

    texts = [text() for _ in range(200)]
    # DuckDB lets \B match between the bytes of a character, and then fails.
    plain = [t for t in texts if t.isascii()]
    rows = [(i, p, rng.choice(plain if '\\B' in p else texts)) for i, p in enumerate(pats) for _ in range(8)]
    pathlib.Path(tmp, "rows.json").write_text("\n".join(json.dumps(dict(i=i, p=p, s=s)) for i, p, s in rows))
    pathlib.Path(tmp, "texts.json").write_text("\n".join(json.dumps(dict(s=s)) for s in texts))
    duck(f"copy (select row_number() over () as n, i, p, s from read_json('{tmp}/rows.json')) to '{tmp}/rows.parquet'; copy (select row_number() over () as n, s from read_json('{tmp}/texts.json')) to '{tmp}/texts.parquet'")

    def compare(what, sql):
        want = duck(sql)
        out, err = ours(sql + ";")
        if out is None or err: problems.append((what, sql[:300], err[:300])); return 0
        got = json.loads(out or "[]")
        for a, b in zip(want, got):
            if a != b: problems.append((what, a, b)); break
        if len(want) != len(got): problems.append((what, len(want), len(got)))
        return len(want)

    def answers(p, opts):
        o = quote(opts)
        return ", ".join([f"regexp_matches(s, {p}, {o}) as occurs", f"regexp_full_match(s, {p}, {o}) as whole", *(f"regexp_extract(s, {p}, {g}, {o}) as g{g}" for g in range(4)),
                          f"regexp_replace(s, {p}, '<\\0>', {o}) as once", f"regexp_replace(s, {p}, '<\\0>', {quote(opts + 'g')}) as every"])
    jobs = [("column", f"select n, p, s, {answers('p', o)} from '{tmp}/rows.parquet' order by n") for o in ("", "i", "s", "is")]
    # The same as constants, where a pattern is prepared once, several to a query.
    few = [p for p in pats if len(p) < 200 and '\\B' not in p][:600]
    for k in range(0, len(few), 20):
        part = " union all ".join(f"select {k + j} as j, n, s, {answers(quote(p), rng.choice(['', 'i', 's']))} from '{tmp}/texts.parquet' where n <= 60" for j, p in enumerate(few[k:k + 20]))
        jobs.append(("constant", f"select * from ({part}) order by j, n"))
    total = sum(pool.map(lambda j: compare(*j), jobs))
for what, a, b in problems[:10]: print("DIFFER", what, "\n   DuckDB:", a, "\n   ours:  ", b)
print(f"{len(pats)} patterns in {total} comparisons and {len(bad)} that are refused, {len(problems)} differ")
sys.exit(bool(problems))
