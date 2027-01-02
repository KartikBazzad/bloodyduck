#!/usr/bin/env python3
"""Makes the documentation pages of the website, site/docs/, out of docs/*.md.

build-site.py [FOLDER]    writes to FOLDER instead of site/docs

The Markdown files are the source, and stay readable on GitHub. A long one becomes several pages, as PAGES
says. SQL that needs no files can be run in the page. A new section of docs/GUIDE.md or docs/SQL.md has to be
named in PAGES, and this fails if one is not.
"""
import html, json, pathlib, re, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent
GITHUB = "https://github.com/KartikBazzad/bloodyduck"

# Group, and its pages: name, title, what it is for, file, and the sections of it (None for all).
PAGES = [
    ("Start", [
        ("install", "Install", "One line for macOS and Linux, and how to update.", "INSTALL.md", None),
        ("first-steps", "First steps", "Run SQL, use the shell, make a table.", "GUIDE.md", ["Running SQL", "The shell", "Making a table", "Using it from a script"]),
        ("whats-new", "What’s new", "Each version, and what comes with the next one.", "NEWS.md", None),
    ]),
    ("Guide", [
        ("questions", "Asking questions", "Totals, windows, pivots, and matching by the nearest time.", "GUIDE.md", ["Asking questions", "Getting to know a table", "Totals and tables for reading", "Matching by the nearest time"]),
        ("nested", "Lists and structs in a column", "Keep several values in one place, and open them again.", "GUIDE.md", ["Lists in a column", "Values that belong together"]),
        ("files", "Files and folders", "Query Parquet, CSV and JSON where they are, one or thousands.", "GUIDE.md", ["Files", "JSON", "Many files as one table"]),
        ("changing", "Changing data", "Views, keys, rules, transactions, and several databases.", "GUIDE.md", ["Views and changing tables", "Finding and replacing single rows", "Keeping mistakes out", "Changing data safely", "Several databases at once"]),
        ("large-and-fast", "Large data and slow queries", "Work past the end of memory, and find out what takes long.", "GUIDE.md", ["Data larger than memory", "Why is it slow?"]),
    ]),
    ("SQL reference", [
        ("statements", "Statements", "Everything that can start a line of SQL.", "SQL.md", ["Statements"]),
        ("queries", "Queries", "SELECT, joins, subqueries, recursion, totals and pivots.", "SQL.md", ["Queries", "Joins", "Subqueries and recursion", "Totals and pivots"]),
        ("functions", "All functions", "Some 350, each with an example and its result.", "FUNCTIONS.md", None),
        ("using-functions", "Aggregates, windows and your own functions", "How to filter, order and frame them, and how to write some.", "SQL.md", ["Functions", "Aggregates", "Window functions", "Functions of your own"]),
        ("types", "Types and operators", "Numbers, text, dates, intervals and time zones.", "SQL.md", ["Types", "Operators", "Times and time zones"]),
        ("nested-types", "Lists, structs and maps", "Values with other values inside.", "SQL.md", ["Lists", "Structs", "Maps"]),
        ("json", "JSON in a column", "Paths, arrows, and turning it into columns.", "SQL.md", ["JSON"]),
        ("patterns", "Regular expressions", "Find, take out and replace by pattern.", "SQL.md", ["Regular expressions"]),
        ("tables", "Tables, keys and rules", "ALTER TABLE, indexes, ON CONFLICT, MERGE, CHECK and foreign keys.", "SQL.md", ["Changing tables", "Keys and indexes", "Rules and numbers"]),
        ("databases", "Schemas and databases", "Groups of tables, ATTACH, and looking around.", "SQL.md", ["Schemas", "Several database files", "Looking around"]),
        ("reading-and-writing", "Reading and writing files", "All options for Parquet, CSV, JSON, the web and S3.", "SQL.md", ["Reading files", "Writing files"]),
        ("duckdb", "Differences from DuckDB", "Where answers differ, and what is not supported.", "SQL.md", ["Where answers differ", "Not supported"]),
    ]),
    ("From your programs", [
        ("python", "Python", "The database inside your program, with DataFrames in and out.", "PYTHON.md", None),
        ("server", "Server", "For psql, and for drivers and tools made for PostgreSQL.", "SERVER.md", None),
        ("c", "C library", "A small header, parameters and Arrow results.", "C.md", None),
        ("extensions", "Extensions", "Functions and file formats in Python, C or any other language.", "EXTENSIONS.md", None),
    ]),
    ("The project", [
        ("how-it-works", "How it works", "Storage, query execution, transactions and testing.", "DESIGN.md", None),
        ("roadmap", "Roadmap", "What comes next, and why.", "ROADMAP.md", None),
    ]),
]
# Where a link to a whole file leads, if that is several pages.
WHOLE = {"GUIDE.md": "first-steps", "SQL.md": "statements"}

def esc(s): return html.escape(s, quote=True)
def anchor(h): return re.sub(r"[^\w\- ]", "", h.lower()).strip().replace(" ", "-")
def plain(md): return re.sub(r"\]\([^)]*\)|[`*\[]", "", md).replace("\\|", "|")

# ---------------------------------------------------------------- code

WORDS = set("""select from where group by order having limit offset with recursive as on using join left right full inner outer cross semi anti asof natural
lateral union all except intersect distinct and or not in is null true false like ilike similar to between exists any case when then else end create replace
temp temporary table view if function macro sequence index unique schema secret drop cascade alter add column rename type set default constraint primary key
references foreign check delete update insert into values returning conflict do nothing merge matched source copy format partition_by append attach detach use
describe summarize show explain analyze pivot unpivot name value qualify over partition window rows range groups preceding following current row unbounded
filter cast try_cast interval date time timestamp timestamptz map struct at zone begin commit rollback savepoint release checkpoint load rollup cube grouping
sets nulls first last asc desc exclude columns lambda for ordinality generated always identity start increment reset within no data truncate""".split())
CODE = {
    "sql": r"(?P<c>--[^\n]*)|(?P<s>\$\$.*?\$\$|'(?:[^']|'')*')|(?P<n>\b\d+(?:\.\d+)?\b)|(?P<w>[A-Za-z_]\w*)",
    "python": r"(?P<c>#[^\n]*)|(?P<s>\"\"\".*?\"\"\"|\"[^\"\n]*\"|'[^'\n]*')|(?P<n>\b\d+(?:\.\d+)?\b)|(?P<k>\b(?:import|from|as|with|for|in|if|else|elif|def|return|print|not|and|or|None|True|False|while|try|except|raise|class|yield|lambda)\b)",
    "c": r"(?P<c>//[^\n]*|/\*.*?\*/)|(?P<s>\"(?:\\.|[^\"\\\n])*\"|'(?:\\.|[^'\\])+')|(?P<n>\b\d+(?:\.\d+)?\b)|(?P<k>\#\w+|\b(?:int|char|const|void|return|if|else|for|while|static|struct|double|size_t|int64_t|NULL|break|switch|case|uint8_t|bool)\b)",
    "sh": r"(?P<c>(?<!\S)#[^\n]*)|(?P<s>\"[^\"]*\"|'[^']*')",
}
CODE["bash"], CODE["go"] = CODE["sh"], CODE["c"].replace("int|char", "func|range|nil|err|int|char")
def highlight(kind, code):
    out, end = [], 0
    for m in re.finditer(CODE.get(kind, r"(?!)"), code, re.S):
        which = m.lastgroup
        if which == "w":
            if m[0].lower() not in WORDS: continue
            which = "k"
        out.append(esc(code[end:m.start()]) + f'<span class="{which}">{esc(m[0])}</span>')
        end = m.end()
    return "".join(out) + esc(code[end:])

# What a web page cannot do: it has no files, no network and no other programs.
NEEDS_MORE = re.compile(r"\.(parquet|csv|json|bdb|txt)\b|https?://|s3://|\bglob\(|\bcopy\b|\bsecret|\bcheckpoint\b|\bload\b|temp_directory|memory_limit|years/|america/|set s3_", re.I)
CHANGES = re.compile(r"(?:^|;)\s*(create|insert|update|delete|alter|drop|merge|truncate)\b", re.I)
def runs(code): return not NEEDS_MORE.search(code)

def boxes(text):
    """The tables in what the shell printed: for each one names, types, rows and the line below it."""
    found, now = [], None
    for line in text.rstrip("\n").split("\n"):
        if line.startswith("┌"): now = {"cells": [], "rule": None, "note": ""}; found.append(now)
        elif line.startswith("├"): now["rule"] = len(now["cells"])
        elif line.startswith("│"): now["cells"].append([c[1:-1] for c in line[1:-1].split("│")])
        elif line.startswith("└"): pass
        elif now and re.fullmatch(r"[\d,]+ rows?", line): now["note"] = line
        else: return None
    return [(b["cells"][0], b["cells"][1], b["cells"][2:], b["note"]) for b in found if b["rule"] == 2] or None
NUMBER = re.compile(r"(bigint|double|decimal\(.*\))$", re.I)
def result(text):
    tables = boxes(text)
    if not tables: return f'<pre class="printed" tabindex="0">{esc(text)}</pre>'
    out = []
    for names, types, rows, note in tables:
        num = [' class="num"' if NUMBER.match(t.strip()) else "" for t in types]
        cell = lambda v, n: f'<td class="null">NULL</td>' if v.strip() == "NULL" else f"<td{n}>{esc(v.strip() if n else v.rstrip())}</td>"
        out.append("<table><thead><tr>" + "".join(f'<th scope="col"{n}>{esc(a.strip())}<small>{esc(t.strip())}</small></th>' for a, t, n in zip(names, types, num))
            + "</tr></thead><tbody>" + "".join("<tr>" + "".join(cell(v, n) for v, n in zip(r, num)) + "</tr>" for r in rows) + f"</tbody></table><p>{note}</p>")
    return "".join(out)

# ---------------------------------------------------------------- Markdown, as far as these files use it

def split_row(line): return [c.strip() for c in re.split(r"(?<!\\)\|", line.strip())[1:-1]]

class Page:
    def __init__(self, name, title, about, file, wanted, group):
        self.name, self.title, self.about, self.file, self.wanted, self.group = name, title, about, file, wanted, group
        self.blocks, self.heads, self.index, self.setup, self.shown = [], [], [], [], None

class Site:
    def __init__(self):
        self.pages = [Page(*p, group) for group, pages in PAGES for p in pages]
        self.places = {}   # (file, anchor) -> address
        self.sections = {}
        for file in {p.file for p in self.pages}: self.sections[file] = self.read(file)
        for p in self.pages: self.claim(p)
        for file, parts in self.sections.items():
            named = [s for p in self.pages if p.file == file for s in (p.wanted or parts)]
            for s in parts:
                if s and named.count(s) != 1: sys.exit(f"build-site.py: the section “{s}” of docs/{file} is on {named.count(s)} pages. Put it in PAGES")
        for p in self.pages: self.prepare(p)

    def read(self, file):
        """The sections of a file by their headings. What is before the first is under ''."""
        text = re.sub(r"\A# .*\n", "", (ROOT / "docs" / file).read_text())
        parts, name, fence = {"": []}, "", False
        for line in text.split("\n"):
            if line.startswith("```"): fence = not fence
            if line.startswith("## ") and not fence: name = line[3:]; parts[name] = []
            else: parts[name].append(line)
        return parts

    def claim(self, p):
        parts = self.sections[p.file]
        names = p.wanted or [s for s in parts if s]
        p.alone = bool(p.wanted) and len(names) == 1
        p.lines = []
        if p.wanted is None or WHOLE.get(p.file) == p.name: p.lines += parts[""]
        self.places.setdefault((p.file, ""), f"{WHOLE.get(p.file, p.name)}.html")
        for s in names:
            if s not in parts: sys.exit(f"build-site.py: docs/{p.file} has no section “{s}”")
            # The title of the page says it already.
            bare = p.alone or s == p.title
            self.places[p.file, anchor(s)] = f"{p.name}.html" + ("" if bare else "#" + anchor(s))
            fence = False
            for line in parts[s]:
                if line.startswith("```"): fence = not fence
                if line.startswith("### ") and not fence: self.places[p.file, anchor(line[4:])] = f"{p.name}.html#{anchor(line[4:])}"
            p.lines += ([] if bare else ["## " + s]) + [("#" + l[2:] if p.alone and re.match(r"#{3,} ", l) else l) for l in parts[s]]

    def prepare(self, p):
        """What the examples of a page need: everything in its file before them that makes or changes a table."""
        own = re.findall(r"^```sql\n(.*?)^```", "\n".join(p.lines), re.S | re.M)
        whole = "\n".join(sum(([f"## {s}"] + lines for s, lines in self.sections[p.file].items()), []))
        every = re.findall(r"^```sql\n(.*?)^```", whole, re.S | re.M)
        for code in every:
            if code in own: break
            if runs(code) and CHANGES.search(code): p.setup.append(code)
        if p.setup and not (p.shown in own): p.shown = every[0]

    def link(self, page, to):
        if re.match(r"https?:", to): return to
        file, _, part = to.partition("#")
        if file.startswith("../"): return f"{GITHUB}/blob/main/{file[3:]}" + (f"#{part}" if part else "")
        at = self.places.get((file or page.file, part))
        if not at: sys.exit(f"build-site.py: docs/{page.file} links to {to}, which is on no page")
        return at[len(page.name) + 5:] or "#top" if at.split("#")[0] == page.name + ".html" else at

    def inline(self, page, s):
        kept = []
        def keep(h): kept.append(h); return f"\x00{len(kept) - 1}\x00"
        s = re.sub(r"``(.+?)``|`([^`]+)`", lambda m: keep(f"<code{' class=' + chr(34) + 'nb' + chr(34) if len(m[0]) < 24 else ''}>{esc((m[1] or m[2]).strip().replace(chr(92) + '|', '|'))}</code>"), s)
        s = s.replace("\\|", "|").replace("\\*", keep("*"))
        s = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", lambda m: keep(f'<a href="{esc(self.link(page, m[2]))}">') + m[1] + keep("</a>"), s)
        s = esc(s).replace("&#x27;", "’").replace("&quot;", '"')
        s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s, flags=re.S)
        s = re.sub(r"(?<![\w*])\*([^\s*][^*]*?)\*(?![\w*])", r"<em>\1</em>", s)
        while "\x00" in s: s = re.sub("\x00(\\d+)\x00", lambda m: kept[int(m[1])], s)
        return s

    def body(self, page):
        out, lines, i = [], page.lines, 0
        page.heads, page.index, page.blocks, page.named = [], [], [], set()
        here = {"h": "", "a": "", "x": []}
        page.index.append(here)
        def note(text): here["x"].append(plain(text))
        code = None   # the last runnable block, which a ```text after it belongs to
        while i < len(lines):
            line = lines[i]
            if not line.strip(): i += 1; continue
            if m := re.match(r"(#{2,4}) (.*)", line):
                level, text, a = len(m[1]), m[2], anchor(m[2])
                here = {"h": plain(text), "a": a, "x": []}
                page.index.append(here)
                page.index_head = here["h"]
                if level < 4: page.heads.append((level, plain(text), a))
                out.append(f'<h{level} id="{a}"><a class="self" href="#{a}">{self.inline(page, text)}</a></h{level}>')
                i, code = i + 1, None
            elif m := re.match(r"```(\w*)", line):
                j = i + 1
                while not lines[j].startswith("```"): j += 1
                text = "\n".join(lines[i + 1:j]) + "\n"
                i = j + 1
                if m[1] == "text" and code is not None and out[-1].endswith("</div>"):
                    out[-1] = out[-1][:-6] + f'<div class="out" tabindex="0" role="region" aria-label="Result">{result(text)}</div></div>'
                    if page.blocks and code >= 0: page.blocks[code]["want"] = boxes(text)
                elif m[1] == "text": out.append(f'<div class="code"><pre class="printed" tabindex="0">{esc(text)}</pre></div>')
                else:
                    live = m[1] == "sql" and runs(text)
                    if live: page.blocks.append({"sql": text, "changes": bool(CHANGES.search(text)), "want": None})
                    code = len(page.blocks) - 1 if live else -1
                    note(text)
                    edit = ' contenteditable="plaintext-only" role="textbox" aria-multiline="true" aria-label="SQL, which you can change and run" spellcheck="false" autocapitalize="off"' if live else ""
                    attrs = (' data-live' + (' data-changes' if page.blocks[-1]["changes"] else "")) if live else ""
                    short = " short" if not live and text.count("\n") < 3 and max(map(len, text.split("\n"))) < 70 else ""
                    out.append(f'<div class="code{short}"{attrs}><div class="tools">' + ('<button type="button" class="go">Run</button>' if live else "") + '<button type="button" class="copy">Copy</button></div>'
                        + f'<pre{"" if live else " tabindex=" + chr(34) + "0" + chr(34)}><code{edit}>{highlight(m[1], text.rstrip(chr(10)))}</code></pre></div>')
                continue
            elif line.startswith("|"):
                rows = []
                while i < len(lines) and lines[i].startswith("|"): rows.append(split_row(lines[i])); i += 1
                out.append(self.table(page, rows, note))
            elif re.match(r"(- |\d+\. )", line):
                j = i
                while j < len(lines) and (lines[j].startswith((" ", "- ")) or re.match(r"\d+\. ", lines[j]) or (not lines[j].strip() and j + 1 < len(lines) and re.match(r"(  |- )", lines[j + 1]))): j += 1
                items = lines[i:j]
                i = j
                # The list of sections at the top of a file: the page has its own.
                if all(re.fullmatch(r"- \[.*\]\(#[^)]*\)", l.strip()) for l in items if l.strip()): continue
                out.append(self.items(page, items, note))
            else:
                j = i
                while j < len(lines) and lines[j].strip() and not re.match(r"(\||```|#|- |\d+\. )", lines[j]): j += 1
                j = max(j, i + 1)
                text = " ".join(lines[i:j])
                i = j
                if re.fullmatch(r"\*Comes with the next release\..*\*", text): out.append(f'<p class="soon">{self.inline(page, text[1:-1])} <a href="whats-new.html#coming-with-the-next-release">What else is coming</a></p>')
                else: out.append(f"<p>{self.inline(page, text)}</p>")
                note(text)
            if not line.startswith("```"): code = None
        return "\n".join(out)

    def items(self, page, lines, note):
        kind = "ol" if re.match(r"\d+\. ", lines[0]) else "ul"
        groups = []
        for l in lines:
            if re.match(r"(- |\d+\. )", l): groups.append([re.sub(r"^(- |\d+\. )", "", l)])
            elif l.strip(): groups[-1].append(l)
        out = []
        for g in groups:
            n = next((k for k, l in enumerate(g) if k and re.match(r"\s+(- |\d+\. )", l)), len(g))
            text = " ".join(l.strip() for l in g[:n])
            note(text)
            deeper = g[n:]
            inner = ""
            if deeper:
                by = len(deeper[0]) - len(deeper[0].lstrip())
                inner = self.items(page, [l[by:] if l[:by].isspace() else l for l in deeper], note)
            out.append(f"<li>{self.inline(page, text)}{inner}</li>")
        return f"<{kind}>" + "".join(out) + f"</{kind}>"

    def table(self, page, rows, note):
        head, rows = rows[0], rows[2:]
        listed = page.name == "functions"
        out = []
        for r in rows:
            attrs = ""
            if listed:
                names = list(dict.fromkeys(re.findall(r"`(\w+)(?:\([^`]*\))?`", r[0])))
                also = [n for part in re.findall(r"Also ((?:`[^`]+`(?:, | and )?)+)", r[1]) for n in re.findall(r"`(\w+)", part)]
                place = "fn-" + names[0]
                attrs = ("" if place in page.named else f' id="{place}"') + f' data-names="{" ".join(names + also)}"'
                page.named.add(place)
                page.index.append({"f": names + also, "s": plain(r[0].split("` `")[0]), "a": place, "g": page.index_head, "x": plain(r[1])})
            else: note(" ".join(r))
            out.append(f"<tr{attrs}>" + "".join((f'<th scope="row">{self.inline(page, c)}</th>' if k == 0 and not listed else f"<td{' class=' + chr(34) + 'nb' + chr(34) if listed and k == 3 and len(c) < 18 else ''}>{self.inline(page, c)}</td>") for k, c in enumerate(r)) + "</tr>")
        top = "<thead><tr>" + "".join(f'<th scope="col">{self.inline(page, h)}</th>' for h in head) + "</tr></thead>" if any(head) else ""
        return f'<div class="wide{" funcs" if listed else ""}" tabindex="0" role="region" aria-label="Table"><table>{top}<tbody>{"".join(out)}</tbody></table></div>'

    # ------------------------------------------------------------ the pages around it

    def nav(self, now):
        out = []
        for group, pages in PAGES:
            out.append(f"<h2>{group}</h2><ul>" + "".join(f'<li><a href="{p[0]}.html"{" aria-current=" + chr(34) + "page" + chr(34) if p[0] == now else ""}>{p[1]}</a></li>' for p in pages) + "</ul>")
        return "".join(out)

    def shell(self, title, about, body, extra=""):
        return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(about)}">
<link rel="icon" href="../icon.svg" type="image/svg+xml">
<link rel="stylesheet" href="../style.css">
<link rel="stylesheet" href="../docs.css">
<script type="module" src="../docs.js"></script>
</head>
<body class="docs">
<a class="skip" href="#top">Skip to the text</a>
<header class="top">
  <a class="name" href="../index.html">BloodyDuck</a>
  <button type="button" id="find"><span>Search the docs</span> <kbd>/</kbd></button>
  <nav aria-label="Site">
    <a href="index.html">Docs</a>
    <a href="functions.html">Functions</a>
    <a href="whats-new.html">What’s new</a>
    <a href="{GITHUB}">GitHub</a>
  </nav>
</header>
<div class="edge" aria-hidden="true"></div>
{body}
<dialog id="search" aria-label="Search the docs">
  <input type="search" placeholder="A function, a statement, or any word" aria-label="Search" autocomplete="off" autocapitalize="off" spellcheck="false">
  <ol id="hits"></ol>
  <p id="none" role="status"></p>
</dialog>
{extra}</body>
</html>
"""

    def page(self, n):
        p = self.pages[n]
        body = self.body(p)
        # Pages with few headings have nothing to list.
        heads = [h for h in p.heads if h[0] == 2 or len(p.heads) < 30]
        toc = ""
        if len(heads) > 1: toc = '<nav class="toc" aria-label="On this page"><h2>On this page</h2><ul>' + "".join(f'<li class="l{l}"><a href="#{a}">{esc(t)}</a></li>' for l, t, a in heads) + "</ul></nav>"
        steps = []
        for k, cls, word in ((n - 1, "prev", "Before"), (n + 1, "next", "Next")):
            if 0 <= k < len(self.pages): steps.append(f'<a class="{cls}" href="{self.pages[k].name}.html"><small>{word}</small>{self.pages[k].title}</a>')
        start = ""
        if p.shown: start = f'<details class="tables"><summary>The table in these examples</summary><div class="code"><pre><code>{highlight("sql", p.shown.rstrip())}</code></pre></div></details>'
        if p.name == "functions": start = '<div class="filter"><label for="filter">Find a function</label><input id="filter" type="search" autocomplete="off" autocapitalize="off" spellcheck="false"><span role="status" id="left"></span></div>'
        live = f'<script type="application/json" id="setup">{json.dumps(p.setup, ensure_ascii=False).replace("</", "<" + chr(92) + "/")}</script>\n' if p.blocks else ""
        return self.shell(f"{p.title} · BloodyDuck", p.about, f"""<div class="frame">
<div class="side"><button type="button" id="menu" aria-expanded="false" aria-controls="pages">All pages</button><nav id="pages" aria-label="Documentation">{self.nav(p.name)}</nav></div>
<main id="top">
<h1>{p.title}</h1>
<p class="lead">{p.about}</p>
{start}
<article>
{body}
</article>
<nav class="steps-nav" aria-label="Pages before and after">{"".join(steps)}</nav>
<p class="edit"><a href="{GITHUB}/blob/main/docs/{p.file}">This text on GitHub</a></p>
</main>
{toc}
</div>""", live)

    def front(self):
        groups = "".join(f'<section><h2>{g}</h2><ul>' + "".join(f'<li><a href="{p[0]}.html">{p[1]}</a><p>{p[2]}</p></li>' for p in pages) + "</ul></section>" for g, pages in PAGES)
        return self.shell("Documentation · BloodyDuck", "Guide, SQL reference, all functions, Python, C and server.", f"""<main id="top" class="front">
<h1>Documentation</h1>
<p class="lead">New here? <a href="install.html">Install it</a>, then take the <a href="first-steps.html">first steps</a>. Examples with a Run button work right in the page, and you can change them.</p>
<div class="code short"><div class="tools"><button type="button" class="copy">Copy</button></div><pre tabindex="0"><code>curl -fsSL https://kartikbazzad.github.io/bloodyduck/install.sh | sh</code></pre></div>
<div class="all">{groups}</div>
</main>""")

    def write(self, folder):
        folder.mkdir(parents=True, exist_ok=True)
        for old in folder.glob("*.html"): old.unlink()
        index = []
        for n, p in enumerate(self.pages):
            (folder / f"{p.name}.html").write_text(self.page(n))
            for e in p.index:
                if "f" not in e:
                    e["x"] = " ".join(" ".join(e["x"]).split())
                    if not e["x"] and not e["h"]: continue
                index.append({"p": p.name, "t": p.title, **e})
        (folder / "index.html").write_text(self.front())
        (folder / "search.json").write_text(json.dumps(index, ensure_ascii=False, separators=(",", ":")))
        return len(self.pages) + 1

if __name__ == "__main__":
    folder = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "site/docs"
    print(f"{Site().write(folder)} pages in {folder}")
