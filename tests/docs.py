#!/usr/bin/env python3
"""Runs every example in the documents, and checks that the SQL reference names every function.

docs.py           fails if an example does, or if its output is not the one in the document
docs.py write     puts the output of today into the documents
"""
import os, pathlib, re, subprocess, sys, tempfile
ROOT = pathlib.Path(__file__).resolve().parent.parent
DUCK = os.environ.get("BLOODYDUCK") or str(ROOT / "bin/bloodyduck")
bad = done = 0

def run(cmd, cwd, sql=None):
    return subprocess.run(cmd, input=sql, capture_output=True, text=True, cwd=cwd, timeout=60, shell=isinstance(cmd, str))

for name in ("docs/GUIDE.md", "docs/SQL.md"):
    path = ROOT / name
    text, out, end = path.read_text(), [], 0
    blocks = list(re.finditer(r"```(\w+)\n(.*?)```", text, re.S))
    with tempfile.TemporaryDirectory() as tmp:
        last = ""
        for b in blocks:
            kind, body = b.groups()
            if kind in ("sql", "bash"):
                p = run([DUCK, "docs.bdb"], tmp, body) if kind == "sql" else run(body.replace("bin/bloodyduck birds.bdb", f"{DUCK} docs.bdb"), tmp)
                done += 1
                last = p.stdout
                if p.returncode or "Error" in p.stderr: bad += 1; print(f"FAIL {name}: {body.strip()[:200]}\n     {p.stderr.strip()[:300]}")
            elif not body.startswith("["):
                if sys.argv[1:] == ["write"]: out.append(text[end:b.start(2)] + last); end = b.end(2)
                elif body != last: bad += 1; print(f"FAIL {name}: the output is not what the document says:\n{last}")
        if out: path.write_text("".join(out) + text[end:])

# README examples need files that are not there, so only its links are checked, like all others.
def anchor(h): return re.sub(r"[^\w\- ]", "", h.lower()).strip().replace(" ", "-")
for name in ("README.md", "docs/GUIDE.md", "docs/SQL.md", "docs/DESIGN.md", "docs/ROADMAP.md"):
    for to in re.findall(r"\]\(([^)]+)\)", (ROOT / name).read_text()):
        if to.startswith("http"): continue
        file, _, part = to.partition("#")
        target = (ROOT / name).parent / file if file else ROOT / name
        heads = [anchor(h) for h in re.findall(r"^#+ (.*)$", target.read_text(), re.M)] if target.exists() else []
        if not target.exists() or (part and part not in heads): bad += 1; print(f"FAIL {name}: the link {to} leads nowhere")

known = (ROOT / "docs/SQL.md").read_text()
names = [n for m in re.findall(r'^        ((?:"[^"]+"(?: \| )?)+) => FuncInfo', (ROOT / "src/funcs.blood").read_text(), re.M) for n in re.findall(r'"(\w+)"', m)]
names += [n for m in re.findall(r'^        ((?:"[^"]+"(?: \| )?)+) => \.Some\(', (ROOT / "src/binder.blood").read_text(), re.M) for n in re.findall(r'"(\w+)"', m)]
names += [n for m in re.findall(r'^        ((?:"[^"]+"(?: \| )?)+) => \.Some\("', (ROOT / "src/stats.blood").read_text(), re.M) for n in re.findall(r'"(\w+)"', m)]
names += [n for m in re.findall(r'^        ((?:"[^"]+"(?: \| )?)+)(?: if [^=]*== "\w+")? => ListInfo', (ROOT / "src/list_funcs.blood").read_text(), re.M) for n in re.findall(r'"(\w+)"', m)]
names += re.findall(r'"(\w+)"', re.search(r'fn is_struct_func.*?\n}', (ROOT / "src/structs.blood").read_text(), re.S)[0])
names += re.findall(r'"(\w+)"', re.search(r'pub fn is_json_func.*?\n}', (ROOT / "src/json_funcs.blood").read_text(), re.S)[0])
# The reference says once that `array_` can stand for `list_`.
names = [n for n in names if n != "list_to_string" and not (n.startswith("array_") and "list_" + n[6:] in names)]
missing = [n for n in names if not re.search(rf"\b{n}\b", known)]
if missing: bad += 1; print("FAIL docs/SQL.md does not name", *missing)
print(f"{done} examples ran and {len(names)} functions are listed, {bad} problems")
sys.exit(bool(bad))
