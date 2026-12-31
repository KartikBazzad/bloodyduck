"""Write extensions for BloodyDuck in Python. This one file is all it takes, and it needs nothing but Python 3.9.

    #!/usr/bin/env python3
    from bloodyduck_extension import Extension
    ext = Extension("greetings", "1.0", "Says hello")

    @ext.function
    def hello(name: str, times: int = 1) -> str:
        return ", ".join(["hello " + name] * times)

    ext.run()

Then, in BloodyDuck:  LOAD 'greetings.py'; SELECT hello('duck');

docs/EXTENSIONS.md says more. https://github.com/KartikBazzad/bloodyduck
"""
import array, datetime, decimal, inspect, itertools, json, os, struct, sys, threading, time

__all__ = ["Extension"]

PROTOCOL = 1
HELLO, CALL, OPEN, READ, CLOSE = 1, 2, 3, 4, 5
HAS, COLUMN, COLUMNS, ROWS, CLOSED, FAILED = 101, 102, 103, 104, 105, 199
BOOL, INT, FLOAT, TEXT, BYTES = 1, 2, 3, 4, 5
FOLD = sys.byteorder == "big"
DAY0 = datetime.date(1970, 1, 1)
TIME0 = datetime.datetime(1970, 1, 1)
ZONED0 = TIME0.replace(tzinfo=datetime.timezone.utc)
MICRO = datetime.timedelta(microseconds=1)
PYTHON = {"int": "BIGINT", "float": "DOUBLE", "str": "VARCHAR", "bytes": "BLOB", "bool": "BOOLEAN", "date": "DATE", "datetime": "TIMESTAMP",
          "time": "TIME", "datetime.date": "DATE", "datetime.datetime": "TIMESTAMP", "datetime.time": "TIME", "timedelta": "INTERVAL",
          "datetime.timedelta": "INTERVAL", "any": "ANY", "typing.any": "ANY", "object": "ANY"}


def sql_type(x, where):
    """A type of Python, or the name of one of SQL as text."""
    if isinstance(x, type): x = x.__name__ if x.__module__ in ("builtins", "datetime") else x.__module__ + "." + x.__name__
    if not isinstance(x, str): x = str(x)
    return PYTHON.get(x.strip().strip("'\"").lower(), x.strip().strip("'\""))


def literal(v):
    """A value as it is written in SQL."""
    if v is None: return "NULL"
    if isinstance(v, bool): return "true" if v else "false"
    if isinstance(v, float) and (v != v or v in (float("inf"), float("-inf"))): return f"'{v}'::DOUBLE"
    if isinstance(v, (int, float, decimal.Decimal)): return str(v)
    return "'" + str(v).replace("'", "''") + "'"


def kind_of(name):
    """How a type travels, and what makes Python's values of what came and the other way round. None changes nothing."""
    n = name.upper()
    if n.endswith("]") or n.startswith(("STRUCT", "MAP")): return TEXT, json.loads, lambda v: json.dumps(v, ensure_ascii=False, default=str)
    if n.startswith(("DECIMAL", "NUMERIC")): return TEXT, decimal.Decimal, lambda v: format(v, "f") if isinstance(v, decimal.Decimal) else str(v)
    if n.startswith(("VARCHAR", "TEXT", "CHAR", "STRING")): return TEXT, None, lambda v: v if isinstance(v, str) else str(v)
    if n == "JSON": return TEXT, None, lambda v: v if isinstance(v, str) else json.dumps(v, ensure_ascii=False, default=str)
    if n == "INTERVAL": return TEXT, None, lambda v: f"{v.days} days {v.seconds * 1000000 + v.microseconds} microseconds" if isinstance(v, datetime.timedelta) else str(v)
    if n.startswith(("BLOB", "BYTEA", "BINARY", "VARBINARY")): return BYTES, None, bytes
    if n.startswith(("DOUBLE", "FLOAT", "REAL")): return FLOAT, None, float
    if n.startswith("BOOL"): return BOOL, bool, bool
    if n == "DATE": return INT, lambda v: DAY0 + datetime.timedelta(v), lambda v: v if type(v) is int else ((v.date() if isinstance(v, datetime.datetime) else v) - DAY0).days
    if n in ("TIMESTAMP WITH TIME ZONE", "TIMESTAMPTZ"): return INT, lambda v: ZONED0 + v * MICRO, lambda v: v if type(v) is int else ((v if v.tzinfo else v.astimezone()) - ZONED0) // MICRO
    if n.startswith(("TIMESTAMP", "DATETIME")): return INT, lambda v: TIME0 + v * MICRO, lambda v: v if type(v) is int else (v.replace(tzinfo=None) - TIME0) // MICRO
    if n.startswith("TIME"): return INT, lambda v: (TIME0 + v * MICRO).time(), lambda v: v if type(v) is int else ((v.hour * 60 + v.minute) * 60 + v.second) * 1000000 + v.microsecond
    return INT, None, int


def packed(code, values):
    a = array.array(code, values)
    if FOLD: a.byteswap()
    return a.tobytes()


def unpacked(code, data):
    a = array.array(code)
    a.frombytes(data)
    if FOLD: a.byteswap()
    return a


def number(n): return struct.pack("<Q", n)
def padded(b): return b + bytes(-len(b) % 8)


def text(s):
    b = s if isinstance(s, (bytes, bytearray)) else str(s).encode()
    return number(len(b)) + padded(b)


def column(name, values):
    """A column as it goes to the engine."""
    kind, _, turn = kind_of(name)
    n = len(values)
    out = [text(name), number(kind)]
    nulls = None in values
    out.append(number(1 if nulls else 0))
    if nulls: out.append(padded(bytes([v is not None for v in values])))
    if kind in (TEXT, BYTES):
        if kind == TEXT: values = [b"" if v is None else (v if type(v) is str and turn is None else turn(v)).encode() for v in values]
        else: values = [b"" if v is None else turn(v) for v in values]
        out.append(packed("Q", [0, *itertools.accumulate(map(len, values))]))
        out.append(padded(b"".join(values)))
    elif kind == BOOL: out.append(padded(bytes([1 if v else 0 for v in values])))
    else:
        zero = 0.0 if kind == FLOAT else 0
        try: out.append(packed("d" if kind == FLOAT else "q", values if not nulls and turn in (int, float) else [zero if v is None else turn(v) for v in values]))
        except TypeError: out.append(packed("d" if kind == FLOAT else "q", [zero if v is None else turn(v) for v in values]))
        except OverflowError: raise OverflowError(f"a value does not fit into {name}") from None
    return b"".join(out)


class Mail:
    """Takes a message apart."""
    def __init__(self, data): self.d, self.at = memoryview(data), 0
    def number(self): self.at += 8; return struct.unpack_from("<Q", self.d, self.at - 8)[0]
    def take(self, n): at = self.at; self.at += (n + 7) // 8 * 8; return self.d[at:at + n]
    def text(self): return str(self.take(self.number()), "utf-8")
    def column(self, n):
        name, kind, nulls = self.text(), self.number(), self.number()
        valid = bytes(self.take(n)) if nulls else None
        if kind in (TEXT, BYTES):
            ends = unpacked("Q", self.take((n + 1) * 8)).tolist()
            b = bytes(self.take(ends[-1]))
            values = [b[ends[i]:ends[i + 1]] for i in range(n)]
            if kind == TEXT: values = [v.decode() for v in values]
        elif kind == BOOL: values = list(self.take(n))
        else: values = unpacked("d" if kind == FLOAT else "q", self.take(n * 8)).tolist()
        turn = kind_of(name)[1]
        if valid is None: return values if turn is None else [turn(v) for v in values]
        if turn is None: return [v if ok else None for v, ok in zip(values, valid)]
        return [turn(v) if ok else None for v, ok in zip(values, valid)]


class Function:
    def __init__(self, f, name, returns, table, batch, volatile, nulls, endings):
        self.f, self.name, self.table, self.batch, self.volatile, self.nulls = f, name or f.__name__, table, batch, volatile, nulls
        self.endings = [endings] if isinstance(endings, str) else list(endings or [])
        self.about = (inspect.getdoc(f) or "").split("\n\n")[0].replace("\n", " ")
        self.params, self.many = [], False
        for p in inspect.signature(f).parameters.values():
            if p.kind is p.VAR_KEYWORD: raise TypeError(f"{self.name}() cannot have **{p.name}")
            if p.annotation is p.empty: ty = "ANY" if p.default is p.empty or p.default is None else sql_type(type(p.default), self.name)
            else: ty = sql_type(p.annotation, self.name)
            if p.kind is p.VAR_POSITIONAL: self.many = True
            elif self.many: raise TypeError(f"{self.name}() cannot have parameters after *")
            self.params.append((p.name, ty, None if p.default is p.empty else literal(p.default)))
        given = returns if returns is not None else inspect.signature(f).return_annotation
        if table: self.returns = ""
        elif given in (inspect.Signature.empty, None): raise TypeError(f"{self.name}() has to say what it returns, as in def {self.name}(...) -> str")
        else: self.returns = sql_type(given, self.name)

    def described(self):
        flags = self.table | self.volatile << 1 | self.nulls << 2 | self.many << 3
        out = [text(self.name), text(self.about), number(flags), text(self.returns), number(len(self.params))]
        for name, ty, default in self.params:
            out += [text(name), text(ty), number(0 if default is None else 1)]
            if default is not None: out.append(text(default))
        return b"".join(out + [number(len(self.endings)), *map(text, self.endings)])

    def call(self, n, args):
        if self.batch:
            out = self.f(*args)
            out = out.tolist() if hasattr(out, "tolist") else list(out)
            if len(out) != n: raise ValueError(f"it got {n} rows and returned {len(out)}")
            return out
        if not args: return [self.f() for _ in range(n)]
        return list(map(self.f, *args))


def leave_with(parent):
    """Ends the program if BloodyDuck is gone while it works. Else it would only notice at the next message."""
    while os.getppid() == parent: time.sleep(0.5)
    os._exit(0)


class Extension:
    def __init__(self, name, version="", about=""):
        self.name, self.version, self.about, self.functions = name, version, about, {}

    def _add(self, f, **how):
        def wrap(g):
            x = Function(g, **how)
            self.functions[x.name.lower()] = x
            return g
        return wrap if f is None else wrap(f)

    def function(self, f=None, *, name=None, returns=None, batch=False, volatile=False, nulls=False):
        """A function that gives a value for each row. The annotations of its parameters and of its result say the types: those of
        Python, or any type of SQL as text, such as "DECIMAL(12,2)" or "BIGINT[]".

        batch     it gets a list for each parameter, with the values of many rows, and returns a list
        volatile  the result can be another one each time, as with random()
        nulls     it wants to see NULL, as None. Otherwise the result is NULL when an argument is."""
        return self._add(f, name=name, returns=returns, table=False, batch=batch, volatile=volatile, nulls=nulls, endings=())

    def table(self, f=None, *, name=None, endings=()):
        """A function for FROM. It returns its columns, {"name": "TYPE", ...}, and an iterable of rows. Instead of the rows it
        can return a function: that gets a list of the names that the query needs, and returns rows with only those. A third
        value can say about how many rows there are. With endings=[".xyz"], FROM 'file.xyz' calls it too."""
        return self._add(f, name=name, returns=None, table=True, batch=False, volatile=False, nulls=True, endings=endings)

    def _open(self, m):
        f = self.functions[m.text()]
        got = f.f(*(m.column(1)[0] for _ in range(m.number())))
        columns, rows = got[0], got[1]
        columns = [(n, sql_type(t, f.name)) for n, t in (columns.items() if isinstance(columns, dict) else columns)]
        self.columns, self.rows, self.picked = columns, rows, None
        return b"".join([number(len(columns)), *(text(x) for c in columns for x in c), number(max(0, int(got[2])) if len(got) > 2 and got[2] else 0)])

    def _read(self, m):
        most = m.number()
        want = [m.number() for _ in range(m.number())]
        if self.picked is None:
            self.picked = callable(self.rows)
            self.rows = iter(self.rows([self.columns[i][0] for i in want]) if self.picked else self.rows)
        some = list(itertools.islice(self.rows, most))
        if not some: self._close()
        out = [number(len(some))]
        if some and want:
            for r in some:
                if len(r) != (len(want) if self.picked else len(self.columns)): raise ValueError(f"a row has {len(r)} values, and there are {len(want) if self.picked else len(self.columns)} columns")
            by = list(zip(*some))
            for k, i in enumerate(want):
                try: out.append(column(self.columns[i][1], by[k if self.picked else i]))
                except (TypeError, ValueError, AttributeError, OverflowError) as e: raise ValueError(f'column "{self.columns[i][0]}": {e}') from None
        return b"".join(out)

    def _close(self):
        rows, self.rows, self.columns = getattr(self, "rows", None), None, []
        if hasattr(rows, "close"): rows.close()

    def _answer(self, kind, m):
        if kind == HELLO: return HAS, b"".join([number(PROTOCOL), text(self.name), text(self.version), text(self.about), number(len(self.functions)), *(f.described() for f in self.functions.values())])
        if kind == CALL:
            name = m.text()
            f, n = self.functions[name], m.number()
            try:
                args = [m.column(n) for _ in range(m.number())]
                return COLUMN, number(n) + column(f.returns, f.call(n, args))
            except Exception as e: raise RuntimeError(f"{name}(): {type(e).__name__}: {e}") from e
        if kind == OPEN: return COLUMNS, self._open(m)
        if kind == READ: return ROWS, self._read(m)
        if kind == CLOSE: self._close(); return CLOSED, b""
        raise ValueError(f"there is no message {kind}")

    def run(self):
        """Answers BloodyDuck until it has no more questions."""
        if sys.stdin.isatty():
            print(f"This is {self.name}, an extension for BloodyDuck. To use it there:  LOAD '{os.path.abspath(sys.argv[0])}';\n")
            for f in self.functions.values(): print(f"  {f.name}({', '.join(p[0] for p in f.params)})   {f.about}")
            return
        # What print() writes must not get between the messages.
        out = os.fdopen(os.dup(1), "wb", buffering=0)
        os.dup2(2, 1)
        get = sys.stdin.buffer
        threading.Thread(target=leave_with, args=(os.getppid(),), daemon=True).start()
        while True:
            head = get.read(16)
            if len(head) < 16: return
            mark, kind, size = struct.unpack("<4sIQ", head)
            if mark != b"BDUX": return
            data = get.read(size)
            if len(data) < size: return
            try: kind, body = self._answer(kind, Mail(data))
            except Exception as e:
                if kind in (OPEN, READ): self._close()
                kind, body = FAILED, text(str(e) if isinstance(e, RuntimeError) and e.__cause__ else f"{type(e).__name__}: {e}")
            view = memoryview(struct.pack("<4sIQ", b"BDUX", kind, len(body)) + body)
            try:
                while view: view = view[out.write(view):]
            except BrokenPipeError: return
