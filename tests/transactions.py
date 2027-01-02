#!/usr/bin/env python3
"""Random statements in and out of transactions, one at a time, in BloodyDuck and DuckDB.

transactions.py [SCRIPTS] [SEED]    each script runs 45 statements, then opens its database again

Both must fail on the same statements and give the same answers after every step. Every second script also has
savepoints. DuckDB does not know them, so for ROLLBACK TO it rolls everything back and does the statements before
the savepoint once more."""
import os, pathlib, pty, random, subprocess, sys, tempfile, tty
from concurrent.futures import ThreadPoolExecutor
DUCK = os.environ.get("BLOODYDUCK") or str(pathlib.Path(__file__).resolve().parent.parent / "bin/bloodyduck")
FAILED = "Error"

class Ours:
    """The shell as a person uses it: it goes on after an error, and saves after every statement."""
    def __init__(self, db):
        self.keys, side = pty.openpty()
        tty.setraw(side)
        self.p = subprocess.Popen([DUCK, db, "-csv"], stdin=side, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env={**os.environ, "TERM": "dumb"})
        os.close(side)
        self.answer()
    def answer(self):
        got = b""
        while not got.endswith(b"duck> "):
            more = os.read(self.p.stdout.fileno(), 65536)
            assert more, f"the shell ended: {got}"
            got += more
        return got[:-6].decode()
    def run(self, q):
        os.write(self.keys, (q + ";\n").encode())
        self.said = got = self.answer()
        if FAILED in got: return FAILED
        return sorted(got.splitlines()[1:]) if is_query(q) else []
    def leave(self):
        os.write(self.keys, b".quit\n")
        self.p.communicate(timeout=20)
        os.close(self.keys)
        assert self.p.returncode == 0, self.p.returncode

def is_query(q): return q.startswith(("select", "show", "describe")) or " returning " in q

def theirs(db, qs, instead={}):
    """`instead` has what to run in place of some statements, without a look at what it says."""
    script = "".join(".print <<\n" + "".join(f"{x};\n" for x in instead[i]) + ".print >>\n" if i in instead else f".print >>\n{q};\n" for i, q in enumerate(qs))
    out = subprocess.run(["duckdb", "-no-agent", "-csv", "-noheader", "-nullvalue", "", db], input=script, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True).stdout
    parts = [p.split("<<\n")[0] for p in out.split(">>\n")[1:]]
    assert len(parts) == len(qs), out
    return [[] if i in instead else FAILED if FAILED in p else sorted(p.splitlines()) if is_query(q) else [] for i, (p, q) in enumerate(zip(parts, qs))]

LOOK = "select count(*), count(v), sum(k), min(k), max(k), min(v), max(v) from {}"

def statement(r, have):
    """Mostly statements that work, given the tables that exist."""
    some, new = sorted(have) or ["a"], sorted(set("abc") - have) or ["a"]
    t, u, n = r.choice(some if r.random() < .95 else "abc"), r.choice(new if r.random() < .95 else "abc"), r.choice([1, 1, 3, 50, 2000, 60000, 122880, 130000])
    rows = lambda: f"select range + {r.randrange(1000)} k, case when range % 7 = 3 then null else 'v' || (range % {r.randint(1, 90)}) end v from range({n})"
    kinds = [
        (9, lambda: f"begin{r.choice(['', '', '', ' transaction', ' work', ' read write'])}"), (1, lambda: "begin read only"), (1, lambda: "start transaction"),
        (6, lambda: r.choice(["commit", "commit", "end", "commit work"])), (5, lambda: r.choice(["rollback", "rollback", "abort", "rollback transaction"])),
        (7, lambda: f"create table {u} (k bigint not null, v varchar)"), (4, lambda: f"create table {u} as {rows()}"), (3, lambda: f"create or replace table {r.choice('abc')} as {rows()}"),
        (4, lambda: f"drop table {t}"), (3, lambda: f"drop table if exists {t}"),
        (10, lambda: f"insert into {t}(k, v) {rows()}"), (2, lambda: f"insert into {t} {rows()}"), (6, lambda: f"insert into {t} values ({r.randrange(99)}, 'one'), ({r.randrange(99)}, null)"),
        (5, lambda: f"insert into {t} by name select * from {r.choice(some)} where k < {r.randrange(3000)}"),
        (5, lambda: f"delete from {t} where k % {r.randint(2, 9)} = 0"), (2, lambda: f"delete from {t}"), (1, lambda: f"delete from {t} where k < -1"),
        (6, lambda: f"update {t} set k = k + 1{r.choice(['', ' where k > 500', ' where v is null'])}"), (3, lambda: f"update {t} set v = 'new' where k < {r.randrange(2000)}"),
        (9, lambda: LOOK.format(t)), (3, lambda: "show tables"), (3, lambda: "checkpoint"),
        (4, lambda: f"alter table {t} add column if not exists x bigint{r.choice(['', ' default 5', ' default (1 + 1)'])}"), (3, lambda: f"alter table {t} drop column if exists {r.choice('xxyv')}"),
        (2, lambda: f"alter table {t} rename column {r.choice(['x to y', 'y to x', 'v to v', 'k to z', 'z to k'])}"), (2, lambda: f"alter table {t} alter x {r.choice(['set default 9', 'drop default', 'type varchar', 'type bigint', 'set not null', 'drop not null'])}"),
        (1, lambda: f"alter table {t} rename to {u}"), (4, lambda: f"describe {t}"), (3, lambda: f"select count(columns(*)) from {t}"),
        (2, lambda: f"insert into {t}(k) values ({r.randrange(99)}) returning *"), (2, lambda: f"delete from {t} where k % 50 = 3 returning k"), (2, lambda: f"update {t} set k = k + 1 where k < 40 returning k, k * 2"),
        (3, lambda: f"create or replace view w as select k + {r.randrange(9)} as k, v from {t}"), (1, lambda: "drop view if exists w"), (4, lambda: LOOK.format("w")),
        (2, lambda: f"create or replace temp table q as {rows()}"), (1, lambda: "drop table if exists q"), (2, lambda: "insert into q select * from q limit 10"), (3, lambda: LOOK.format("q")),
        # Failures of several kinds. Only the syntax error leaves a transaction usable.
        (1, lambda: f"insert into {t} values (null, 'x')"), (1, lambda: "select nosuch"), (1, lambda: "select cast('x' as bigint)"), (2, lambda: "selec 1"),
    ]
    return r.choices([k[1] for k in kinds], [k[0] for k in kinds])[0]()

class Guess:
    """Follows what a script has done, to choose what comes next, and to tell DuckDB what a savepoint is."""
    def __init__(self, marks): self.have, self.saved, self.broken, self.last, self.marks, self.did, self.savepoints = set(), None, False, "", [], [], marks
    def saw(self, q, failed):
        """Returns what DuckDB has to do instead, if this is about savepoints."""
        w = q.split()
        self.last = q
        about = w[0] in ("savepoint", "release") or w[:2] == ["rollback", "to"]
        if about: assert not failed, f"{q} after {self.did}"
        if w[0] in ("begin", "start"): self.did, self.marks = [], []
        if not failed and not about and w[0] != "checkpoint": self.did.append(q)
        if w[0] == "savepoint": self.marks.append((w[1], len(self.did), set(self.have))); return []
        if about:
            i = max(i for i, m in enumerate(self.marks) if m[0] == w[-1])
            if w[0] == "release": del self.marks[i:]; return []
            del self.marks[i + 1:]
            self.did, self.have, self.broken = self.did[:self.marks[i][1]], set(self.marks[i][2]), False
            return ["rollback", *self.did]
        if failed: self.broken = self.broken or self.saved is not None and w[0] != "selec"
        elif w[0] in ("begin", "start"): self.saved, self.broken = set(self.have), False
        elif w[0] in ("commit", "end", "rollback", "abort"):
            if self.broken or w[0] in ("rollback", "abort"): self.have = self.saved
            self.saved, self.broken = None, False
        elif w[0] == "create" and "table" in w and "temp" not in w: self.have.add(w[w.index("table") + 1])
        elif w[0] == "drop": self.have.discard(w[-1])
        elif w[:2] == ["alter", "table"] and w[3:5] == ["rename", "to"]: self.have = self.have - {w[2]} | {w[5]}
    def next(self, r):
        if self.savepoints and self.saved is not None:
            names = [m[0] for m in self.marks]
            if names and r.random() < (.6 if self.broken else .1): return f"rollback to {r.choice(['', 'savepoint '])}{r.choice(names)}"
            if not self.broken and r.random() < .15: return f"savepoint {r.choice('mno')}"
            if names and not self.broken and r.random() < .06: return f"release {r.choice(['', 'savepoint '])}{r.choice(names)}"
        if self.broken and r.random() < .6 or self.saved is not None and r.random() < .06: return r.choice(["commit", "rollback"])
        while True:
            q = statement(r, self.have)
            if q.startswith(("begin", "start")) and self.saved is not None and r.random() < .9: continue
            if q.startswith(("commit", "end", "rollback", "abort")) and self.saved is None and r.random() < .9: continue
            # DuckDB refuses CHECKPOINT after an UPDATE of no rows, but not after a DELETE of none.
            if q == "checkpoint" and self.saved is not None and not self.last.startswith(("begin", "start", "insert")): continue
            return q

def script(seed):
    r = random.Random(seed)
    after = ["show tables", *(LOOK.format(t) for t in "abcwq"), *(f"describe {t}" for t in "abc")]
    with tempfile.TemporaryDirectory() as d:
        s = Ours(f"{d}/ours.bdb")
        g, qs, got, instead = Guess(seed % 2 == 1), [], [], {}
        for _ in range(45):
            qs.append(g.next(r))
            got.append(s.run(qs[-1]))
            other = g.saw(qs[-1], got[-1] == FAILED)
            if other is not None: instead[len(qs) - 1] = other
        s.leave()
        s = Ours(f"{d}/ours.bdb")
        got += [s.run(q) for q in after]
        s.leave()
        want = theirs(f"{d}/duck.db", qs, instead) + theirs(f"{d}/duck.db", after)
    for i, (a, b) in enumerate(zip(got, want)):
        if "show tables" == (qs + after)[i] and a != FAILED: a = [x.split(",")[0] for x in a]
        if a != b:
            where = "after reopening: " if i >= len(qs) else ""
            print(f"FAIL {seed}: {where}{(qs + after)[i]}\n     ours {a}, DuckDB {b}\n     after: " + "; ".join(qs[:i][-14:]), flush=True)
            return False, 0, 0, 0
    return True, got.count(FAILED), sum(q.startswith(("commit", "end", "rollback", "abort")) and g != FAILED for q, g in zip(qs, got)), sum(len(x) > 0 for x in instead.values())

if __name__ == "__main__":
    SCRIPTS, SEED = int(sys.argv[1]) if len(sys.argv) > 1 else 100, int(sys.argv[2]) if len(sys.argv) > 2 else 1
    with ThreadPoolExecutor(4) as pool: done = list(pool.map(script, range(SEED * 10000, SEED * 10000 + SCRIPTS)))
    ok = sum(d[0] for d in done)
    print(f"{ok} of {SCRIPTS} scripts match DuckDB, with {sum(d[2] for d in done)} transactions ended, {sum(d[3] for d in done)} ways back to a savepoint and {sum(d[1] for d in done)} statements refused")
    sys.exit(ok != SCRIPTS or not ok)
