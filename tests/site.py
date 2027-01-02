#!/usr/bin/env python3
"""Checks the website: that the documentation pages can be made, that no link leads nowhere, and that the
examples with a Run button work in the web engine and give what the page says. The last needs node."""
import html, importlib.util, json, pathlib, re, shutil, subprocess, sys, tempfile
ROOT = pathlib.Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("build_site", ROOT / "tools/build-site.py")
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)
bad = 0
def fail(*what):
    global bad
    bad += 1
    print("FAIL", *what)

# The same steps as in site/docs.js: an example starts from the database that the ones before it made.
RUN = """
import { readFileSync } from "node:fs";
import { Engine } from "./engine.mjs";
const engine = await Engine.load(readFileSync(process.argv[2])), answers = [];
for (const page of JSON.parse(readFileSync(0, "utf8"))) {
  const ask = async (sql, image) => { engine.image = image; const out = await engine.run(sql); return { ...out, image: engine.image }; };
  const first = await ask(page.setup.join("\\n"), new Uint8Array());
  let image = first.image;
  const got = [];
  for (const b of page.blocks) {
    const out = await ask(b.sql, image);
    if (b.changes) image = out.image;
    got.push({ error: out.error, tables: out.results.filter((r) => r.cols).map((r) => ({ cols: r.cols, rows: r.rows })) });
  }
  answers.push({ setup: first.error, got });
}
console.log(JSON.stringify(answers));
"""

site = build.Site()
with tempfile.TemporaryDirectory() as tmp:
    tmp = pathlib.Path(tmp)
    for f in (ROOT / "site").iterdir():
        if f.is_file() and f.suffix != ".wasm": shutil.copy(f, tmp)
    (tmp / "bloodyduck.wasm").touch()
    pages = site.write(tmp / "docs")
    files = {f: f.read_text() for f in [*tmp.glob("*.html"), *tmp.glob("docs/*.html")]}
    ids = {}
    for f, text in files.items():
        found = re.findall(r'\sid="([^"]+)"', text)
        for twice in {i for i in found if found.count(i) > 1}: fail(f.name, "has two places called", twice)
        ids[f.resolve()] = set(found)
    # The home page styles some places by their name. A heading with that name would look like them.
    styled = set(re.findall(r"#([a-z][\w-]*)", (ROOT / "site/style.css").read_text()))
    for f in tmp.glob("docs/*.html"):
        for i in ids[f.resolve()] & styled: fail(f.name, "has a place called", i, "which site/style.css uses for the home page")
    links = 0
    for f, text in files.items():
        for to in re.findall(r'\s(?:href|src)="([^"]+)"', text):
            to = html.unescape(to)
            if re.match(r"https?:", to):
                # Our own documents are on the site, so nothing there leads to GitHub's copy by mistake.
                if f.parent == tmp and "/blob/main/docs/" in to: fail(f.name, "links to GitHub and not to the page:", to)
                continue
            links += 1
            file, _, part = to.partition("#")
            target = (f.parent / file).resolve() if file else f.resolve()
            if not target.exists(): fail(f.name, "links to", to, "which is not there")
            elif part and part not in ids.get(target, ()): fail(f.name, "links to", to, "but there is no such place")
    for e in json.loads((tmp / "docs/search.json").read_text()):
        if e["a"] and e["a"] not in ids[(tmp / f"docs/{e['p']}.html").resolve()]: fail("the search leads to", e["p"], e["a"], "which is not there")

    ran = 0
    live = [p for p in site.pages if p.blocks]
    if shutil.which("node"):
        shutil.copy(ROOT / "site/engine.js", tmp / "engine.mjs")
        (tmp / "run.mjs").write_text(RUN)
        p = subprocess.run(["node", str(tmp / "run.mjs"), str(ROOT / "site/bloodyduck.wasm")], capture_output=True, text=True,
            input=json.dumps([{"setup": p.setup, "blocks": p.blocks} for p in live]))
        if p.returncode: fail("the examples did not run:", p.stderr[-800:])
        else:
            for page, a in zip(live, json.loads(p.stdout)):
                if a["setup"]: fail(f"{page.name}: what its examples need fails: {a['setup']}")
                for b, got in zip(page.blocks, a["got"]):
                    ran += 1
                    if got["error"]: fail(f"{page.name}: {b['sql'].strip()[:160]}\n     {got['error']}")
                    elif b["want"]:
                        want = [[[c.strip() for c in row] for row in rows] for _, _, rows, _ in b["want"]]
                        have = [[["NULL" if c is None else c.strip() for c in row] for row in t["rows"]] for t in got["tables"]]
                        if want != have: fail(f"{page.name}: {b['sql'].strip()[:160]}\n     page {want}\n     engine {have}")
    else: print("skipped: the examples, because node is not there")
print(f"{pages} pages, {links} links and {ran} examples, {bad} problems")
sys.exit(bool(bad))
