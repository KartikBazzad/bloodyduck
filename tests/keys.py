#!/usr/bin/env python3
"""Random changes to a table with keys and indexes, next to a model of it in Python.

keys.py [SCRIPTS] [SEED]    each script runs 60 statements, some in transactions, and opens its database again now and then

After every statement the table must be what the model says, rows must be found by their keys, and
check_indexes() must find nothing wrong. Every third script has little memory."""
import collections, os, random, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
from transactions import Ours, FAILED

SCRIPTS, SEED = int(sys.argv[1]) if len(sys.argv) > 1 else 40, int(sys.argv[2]) if len(sys.argv) > 2 else 1

class Clash(Exception): pass

class Model:
    """k -> (u, v), and which k has each u."""
    def __init__(self, rows=None): self.rows = dict(rows or {}); self.us = {u: k for k, (u, _) in self.rows.items() if u is not None}
    def copy(self): m = Model.__new__(Model); m.rows, m.us = dict(self.rows), dict(self.us); return m
    def put(self, k, u, v):
        if k is None or k in self.rows or (u is not None and u in self.us): raise Clash
        self.rows[k] = (u, v)
        if u is not None: self.us[u] = k
    def drop(self, k):
        u, v = self.rows.pop(k)
        if u is not None: del self.us[u]
        return u, v
    def change(self, new):
        """new: k -> (k, u, v), all at once."""
        for k in new: self.drop(k)
        for r in new.values(): self.put(*r)

def text(x): return "null" if x is None else f"'{x}'" if isinstance(x, str) else str(x)

def rows_for(r, m):
    """SQL for some rows, and what they are. Bulk rows are made of a formula."""
    if r.random() < .6:
        some = [(r.randrange(300), r.choice([None, f"u{r.randrange(300)}", f"b{r.randrange(3000)}"]), r.randrange(10)) for _ in range(r.randint(1, 6))]
        return "(values " + ", ".join(f"({text(k)}, {text(u)}::varchar, {v})" for k, u, v in some) + ") s(k, u, v)", some
    n, step, at, mod = r.choice([20, 1000, 40000, 122880, 150000]), r.choice([1, 1, 3, 7]), r.choice([0, 100, 200000, -5000, 1000000]), r.choice([1, 4])
    u = r.choice(["null::varchar", f"case when range % 3 > 0 then 'b' || (range * {step} + {at}) end"])
    some = [(i * step + at, f"b{i * step + at}" if "case" in u and i % 3 else None, i // mod % 10) for i in range(n)]
    return f"(select range * {step} + {at} as k, {u} as u, range // {mod} % 10 as v from range({n})) s", some

def change(r, m):
    """A statement and what the model is after it, or None if it has to fail."""
    kind = r.choices(["insert", "nothing", "update_k", "replace", "set_v", "move_k", "set_u", "delete", "merge", "all", "swap"], [6, 5, 4, 2, 4, 3, 2, 6, 5, 1, 1])[0]
    after = m.copy()
    try:
        if kind in ("insert", "nothing", "update_k", "replace"):
            sql, some = rows_for(r, m)
            if kind == "insert":
                q = f"insert into t(k, u, v) select k, u, v from {sql}"
                for x in some: after.put(*x)
            elif kind == "nothing":
                q = f"insert into t(k, u, v) select k, u, v from {sql} on conflict do nothing"
                for x in some:
                    try: after.put(*x)
                    except Clash: pass
            else:
                q = f"insert into t(k, v) select k, v from {sql} on conflict (k) do update set v = t.v + excluded.v" if kind == "update_k" else f"insert into t(k, v) select k, v from {sql} on conflict (k) do update set v = excluded.v, u = null where excluded.v > 3"
                seen = set()
                for k, _, v in some:
                    if k in seen: continue
                    seen.add(k)
                    if k not in after.rows: after.put(k, None, v)
                    elif kind == "update_k": u, w = after.drop(k); after.put(k, u, v + w)
                    elif v > 3: after.drop(k); after.put(k, None, v)
            return q, after
        lo, mod, rest = r.choice([-10**9, 0, 50, 100000]), r.choice([1, 2, 3, 50, 1000]), 0
        hit = [k for k in m.rows if k >= lo and k % mod == rest]
        where = f"k >= {lo} and (k % {mod} + {mod}) % {mod} = 0"
        if kind == "set_v": q = f"update t set v = v + 1 where {where}"; after.change({k: (k, m.rows[k][0], m.rows[k][1] + 1) for k in hit})
        elif kind == "move_k": by = r.choice([1, 2, 1000003]); q = f"update t set k = k + {by} where {where}"; after.change({k: (k + by, *m.rows[k]) for k in hit})
        elif kind == "set_u": q = f"update t set u = 'n' || k where {where}"; after.change({k: (k, f"n{k}", m.rows[k][1]) for k in hit})
        elif kind == "delete":
            q = f"delete from t where {where}"
            for k in hit: after.drop(k)
        elif kind == "all": q = "delete from t"; after = Model()
        elif kind == "swap": q = f"update t set k = 299 - k where k between 0 and 299"; after.change({k: (299 - k, *m.rows[k]) for k in m.rows if 0 <= k < 300})
        else:
            sql, some = rows_for(r, m)
            some = list({k: (k, u, v) for k, u, v in reversed(some)}.values())
            if not sql.startswith("(select range"): sql = "(values " + ", ".join(f"({text(k)}, {text(u)}::varchar, {v})" for k, u, v in some) + ") s(k, u, v)"
            q = f"merge into t using {sql} on t.k = s.k when matched and s.v < 3 then delete when matched then update set v = s.v when not matched and s.v <> 5 then insert (k, v) values (s.k, s.v)"
            for k, _, v in some:
                if k in after.rows:
                    u, _ = after.drop(k)
                    if v >= 3: after.put(k, u, v)
                elif v != 5: after.put(k, None, v)
        return q, after
    except Clash: return q, None

def looks(r, m):
    """Questions with their answers."""
    known = r.sample(sorted(m.rows), min(3, len(m.rows))) + [r.randrange(300), 10**7]
    out = [("select count(*), count(u), sum(k), sum(v) from t", [f"{len(m.rows)},{len(m.us)},{sum(m.rows) if m.rows else ''},{sum(v for _, v in m.rows.values()) if m.rows else ''}"])]
    show = lambda k: [f"{k},{'' if m.rows[k][0] is None else m.rows[k][0]},{m.rows[k][1]}"] if k in m.rows else []
    k = r.choice(known)
    out.append((f"select * from t where k = {k}", show(k)))
    out.append((f"select * from t where k in ({', '.join(map(str, known))})", sorted(sum((show(x) for x in set(known)), []))))
    u = r.choice(sorted(m.us)[:50] + ["u7"])
    out.append((f"select k from t where u = '{u}'", [str(m.us[u])] if u in m.us else []))
    counts = collections.Counter(v for _, v in m.rows.values())
    v = r.choice([0, 3, 9, 40])
    out.append((f"select count(*) from t where v = {v}", [str(counts[v])]))
    out.append((f"select t.k, t.v from t join (values {', '.join(f'({x})' for x in known)}) s(k) on t.k = s.k", sorted(f"{x},{m.rows[x][1]}" for x in known if x in m.rows)))
    return out

def script(seed):
    r = random.Random(seed)
    with tempfile.TemporaryDirectory() as d:
        db, said = d + "/t.bdb", []
        little = f"set memory_limit = '{r.choice([64, 100])}MB'" if seed % 3 == 0 else None
        def open_db():
            s = Ours(db)
            if little: s.run(little)
            return s
        s = open_db()
        def ask(q, want=None):
            said.append(q)
            since = time.time()
            try: got = s.run(q)
            except AssertionError as e: raise AssertionError(f"script {seed}: {e}\n  " + ";\n  ".join(said[-25:]))
            if time.time() - since > 5: raise AssertionError(f"script {seed}: {time.time() - since:.0f} s for\n  {q}")
            if want is not None and got != want: raise AssertionError(f"script {seed}: {s.said.strip() if got == FAILED else got[:9]} instead of {want if want == FAILED else want[:9]}\n  " + ";\n  ".join(said[-25:]))
        try:
            ask("create table t (k bigint primary key, u varchar unique, v bigint not null)", [])
            m, start, marks = Model(), None, []
            for _ in range(60):
                x = r.random()
                if x < .06 and start is None: ask("begin", []); start, marks = m.copy(), []
                elif x < .10 and start is not None: ask("commit", []); start = None
                elif x < .14 and start is not None: ask("rollback", []); m, start = start, None
                elif x < .17 and start is not None: ask(f"savepoint s{len(marks)}", []); marks.append(m.copy())
                elif x < .20 and start is not None and marks: i = r.randrange(len(marks)); ask(f"rollback to s{i}", []); m, marks = marks[i].copy(), marks[:i + 1]
                elif x < .24: ask(r.choice(["create index if not exists i on t(v)", "drop index if exists i", "create index if not exists j on t(v, k)", "drop index if exists j"]), [])
                elif x < .28 and start is None: ask("checkpoint", [])
                elif x < .32 and start is None: s.leave(); s = open_db(); said.append("-- opened again")
                else:
                    q, after = change(r, m)
                    if start is not None and after is None: ask("savepoint x", [])
                    ask(q, FAILED if after is None else [])
                    if start is not None and after is None: ask("rollback to x", []); ask("release x", [])
                    if after is not None: m = after
                    for q, want in looks(r, m): ask(q, want)
                    ask("select sum(mistakes) from check_indexes()", ["0"])
            s.leave()
        except AssertionError as e: return str(e)

def main():
    with ThreadPoolExecutor(5) as pool: bad = [x for x in pool.map(script, range(SEED, SEED + SCRIPTS)) if x]
    for x in bad[:5]: print(x)
    print(f"{SCRIPTS - len(bad)} of {SCRIPTS} scripts match the model")
    sys.exit(1 if bad else 0)

if __name__ == "__main__": main()
