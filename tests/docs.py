#!/usr/bin/env python3
"""Runs every example in the documents, and checks that docs/FUNCTIONS.md has every function.

docs.py           fails if an example does, or if its output is not the one in the document
docs.py write     puts the output of today into the documents
"""
import csv, os, pathlib, re, shutil, subprocess, sys, tempfile
ROOT = pathlib.Path(__file__).resolve().parent.parent
DUCK = os.environ.get("BLOODYDUCK") or str(ROOT / "bin/bloodyduck")
bad = done = 0

def run(cmd, cwd, sql=None):
    return subprocess.run(cmd, input=sql, capture_output=True, text=True, cwd=cwd, timeout=60, shell=isinstance(cmd, str))

for name in ("docs/GUIDE.md", "docs/SQL.md", "docs/EXTENSIONS.md", "docs/FUNCTIONS.md"):
    path = ROOT / name
    text, out, end = path.read_text(), [], 0
    blocks = list(re.finditer(r"```(\w+)\n(.*?)```", text, re.S))
    with tempfile.TemporaryDirectory() as tmp:
        for f in ("bloodyduck_extension.py", "bloodyduck_extension.h"): shutil.copy(ROOT / "extensions" / f, tmp)
        last = ""
        for b in blocks:
            kind, body = b.groups()
            # What is on the web is made up. remote.py tests such queries.
            if kind == "sql" and re.search(r"from '(https|s3)://", body): continue
            if kind in ("python", "c"): (pathlib.Path(tmp) / re.match(r"(?:#|//) (\S+)\n", body)[1]).write_text(body)
            elif kind in ("sql", "bash"):
                p = run([DUCK, "docs.bdb"], tmp, body) if kind == "sql" else run(re.sub(r"\bbloodyduck birds\.bdb", lambda m: f"{DUCK} docs.bdb", body), tmp)
                done += 1
                last = p.stdout
                if p.returncode or "Error" in p.stderr: bad += 1; print(f"FAIL {name}: {body.strip()[:200]}\n     {p.stderr.strip()[:300]}")
            elif not body.startswith("["):
                if sys.argv[1:] == ["write"]: out.append(text[end:b.start(2)] + last); end = b.end(2)
                elif body != last: bad += 1; print(f"FAIL {name}: the output is not what the document says:\n{last}")
        if out: path.write_text("".join(out) + text[end:])

# Every function in the list has an example, and the result of today.
def cells(line): return [c.strip() for c in re.split(r"(?<!\\)\|", line)]
listed = ROOT / "docs/FUNCTIONS.md"
text = listed.read_text()
made, tables = [], "".join(b + ";" for b in re.findall(r"```sql\n(create table.*?);\n```", text, re.S))
lines = text.split("\n")
rows = [(i, c) for i, c in enumerate(map(cells, lines)) if len(c) == 6 and c[3].startswith("`")]
def example(c): return c[3].strip("`").replace("\\|", "|")
windows = lambda i: text.count("\n", 0, text.index("\n## Aggregates")) < i < text.count("\n", 0, text.index("\n## Window functions"))
p = run([DUCK, "-csv"], ROOT, tables + "".join(f"select coalesce(({example(c)})::varchar, 'NULL') as r{' from walks' if windows(i) else ''};\n" for i, c in rows))
results = [r[0] for r in list(csv.reader(p.stdout.splitlines()))[1::2]]
if p.returncode or len(results) != len(rows): bad += 1; print("FAIL docs/FUNCTIONS.md:", p.stderr[:300] or f"{len(results)} results for {len(rows)} examples")
else:
    done += len(rows)
    for (i, c), got in zip(rows, results):
        want = "`" + got.replace("|", "\\|") + "`"
        if c[4] == want: continue
        if sys.argv[1:] == ["write"]: lines[i] = f"| {c[1]} | {c[2]} | {c[3]} | {want} |"
        else: bad += 1; print(f"FAIL docs/FUNCTIONS.md: {c[3]} gives {want} and not {c[4]}")
    if sys.argv[1:] == ["write"]: listed.write_text("\n".join(lines))

# The pages for programs. Each block of Python goes on from the ones before, and prints what is behind it.
def check(name, blocks, got):
    global bad
    for (kind, body, want), out in zip(blocks, got):
        if (want or "") != out: bad += 1; print(f"FAIL {name}: this printed\n{out}\n     and not\n{want}\n     {body[:200]}")
def examples(name, kind):
    return re.findall(r"```(" + kind + r")\n(.*?)```(?:\n```text\n(.*?)```)?", (ROOT / name).read_text(), re.S)
library = next(iter((ROOT / "bin").glob("libbloodyduck.*")), None)
if library:
    with tempfile.TemporaryDirectory() as tmp:
        py = examples("docs/PYTHON.md", "python")
        try: import pandas, pyarrow
        except ImportError: py = py[:next(i for i, b in enumerate(py) if ".df()" in b[1])]; print("without pandas and pyarrow, only the first examples of docs/PYTHON.md run")
        p = subprocess.run([sys.executable, "-c", "\nprint(end='\\x01')\n".join(b[1] for b in py)], capture_output=True, text=True, cwd=tmp, timeout=100, env={**os.environ, "PYTHONPATH": str(ROOT / "python")})
        if p.returncode: bad += 1; print("FAIL docs/PYTHON.md:", p.stderr[-600:])
        else: check("docs/PYTHON.md", py, p.stdout.split("\x01"))
        c = examples("docs/C.md", "c")
        (pathlib.Path(tmp) / "birds.c").write_text(c[0][1])
        p = run(f"cc -Wall -Wextra -Werror birds.c -I '{ROOT}/lib' -L '{library.parent}' -lbloodyduck -Wl,-rpath,'{library.parent}' -o birds && ./birds", tmp)
        if p.returncode: bad += 1; print("FAIL docs/C.md:", p.stderr[-600:])
        check("docs/C.md", c, [p.stdout])
        done += len(py) + len(c)
else: print("skipped: the examples in Python and C, because tools/build-lib.sh has not built the library")

# README examples need files that are not there, so only its links are checked, like all others.
def anchor(h): return re.sub(r"[^\w\- ]", "", h.lower()).strip().replace(" ", "-")
for name in ("README.md", "docs/GUIDE.md", "docs/SQL.md", "docs/DESIGN.md", "docs/ROADMAP.md", "docs/PYTHON.md", "docs/C.md", "docs/SERVER.md", "docs/EXTENSIONS.md", "docs/FUNCTIONS.md", "docs/INSTALL.md", "docs/NEWS.md"):
    for to in re.findall(r"\]\(([^)]+)\)", (ROOT / name).read_text()):
        if to.startswith("http"): continue
        file, _, part = to.partition("#")
        target = (ROOT / name).parent / file if file else ROOT / name
        heads = [anchor(h) for h in re.findall(r"^#+ (.*)$", target.read_text(), re.M)] if target.exists() else []
        if not target.exists() or (part and part not in heads): bad += 1; print(f"FAIL {name}: the link {to} leads nowhere")

known = (ROOT / "docs/FUNCTIONS.md").read_text()
names = [n for m in re.findall(r'^        ((?:"[^"]+"(?: \| )?)+) => FuncInfo', (ROOT / "src/funcs.blood").read_text(), re.M) for n in re.findall(r'"(\w+)"', m)]
names += [n for m in re.findall(r'^        ((?:"[^"]+"(?: \| )?)+) => \.Some\(', (ROOT / "src/binder.blood").read_text(), re.M) for n in re.findall(r'"(\w+)"', m)]
names += [n for m in re.findall(r'^        ((?:"[^"]+"(?: \| )?)+) => \.Some\("', (ROOT / "src/stats.blood").read_text(), re.M) for n in re.findall(r'"(\w+)"', m)]
names += [n for m in re.findall(r'^        ((?:"[^"]+"(?: \| )?)+)(?: if [^=]*== "\w+")? => ListInfo', (ROOT / "src/list_funcs.blood").read_text(), re.M) for n in re.findall(r'"(\w+)"', m)]
names += re.findall(r'"(\w+)"', re.search(r'fn is_struct_func.*?\n}', (ROOT / "src/structs.blood").read_text(), re.S)[0])
names += re.findall(r'"(\w+)"', re.search(r'pub fn is_json_func.*?\n}', (ROOT / "src/json_funcs.blood").read_text(), re.S)[0])
for file, func in (("maps", "is_map_func"), ("blobs", "is_blob_func")): names += re.findall(r'"(\w+)"', re.search(rf'pub fn {func}.*?\n?}}', (ROOT / f"src/{file}.blood").read_text(), re.S)[0])
names += [n for n in re.findall(r'"(\w+)"', re.search(r'unit_of\(name\)\.is_some\(\) \|\| one_of\(name, \[(.*?)\]', (ROOT / "src/moments.blood").read_text(), re.S)[1])]
names += ["to_" + n for n in re.findall(r'"(\w+)"', re.search(r'one_of\(name\[3\.\.\], \[(.*?)\]', (ROOT / "src/moments.blood").read_text(), re.S)[1])]
# The reference says once that `array_` can stand for `list_`.
names = [n for n in names if n != "list_to_string" and not (n.startswith("array_") and "list_" + n[6:] in names)]
missing = [n for n in names if not re.search(rf"\b{n}\b", known)]
if missing: bad += 1; print("FAIL docs/FUNCTIONS.md does not name", *missing)
print(f"{done} examples ran and {len(names)} functions are listed, {bad} problems")
sys.exit(bool(bad))
