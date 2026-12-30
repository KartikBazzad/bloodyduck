"""Python values as parameters, and the columns of a result as Python values."""

import ctypes
import datetime
import decimal
import uuid
import zoneinfo

from ._library import C

_EPOCH = datetime.datetime(1970, 1, 1)
_DAY = datetime.date(1970, 1, 1).toordinal()
_DIGITS = 38  # What a DECIMAL has room for.
EXACT = decimal.Context(prec=80)


class Unfit(ValueError):
    """A value that no type of BloodyDuck can hold."""


# ---- Parameters


def _quoted(s):
    if "\0" in s:
        raise Unfit("text in a list or a dict cannot have a zero character in it")
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _plain(v):
    """What is behind the numbers of numpy, and None for the missing values of pandas."""
    if type(v).__name__ in ("NaTType", "NAType"):
        return None
    if type(v).__module__ == "numpy" and hasattr(v, "tolist"):
        if type(v).__name__ == "timedelta64" and v.dtype.str[4:] in ("[Y]", "[M]"):
            raise Unfit("numpy's months and years cannot become an INTERVAL; write them in SQL")
        unit = {"datetime64": "datetime64[us]", "timedelta64": "timedelta64[us]"}.get(type(v).__name__)
        v = v.astype(unit).item() if unit else v.tolist()
    return v


def _decimal(v):
    if not v.is_finite():
        raise Unfit(f"DECIMAL has no {v}")
    _, digits, exp = v.as_tuple()
    scale = max(0, -exp)
    return max(len(digits) + max(0, exp), scale, 1), scale


def _merge(a, b):
    """The type for values of both types. A type is a name, or a tuple for DECIMAL, lists, structs and maps."""
    if a == b or b is None:
        return a
    if a is None:
        return b
    if {a, b} <= {"BIGINT", "DOUBLE"}:
        return "DOUBLE"
    if {a, b} == {"DATE", "TIMESTAMP"}:
        return "TIMESTAMP"
    for x, y in ((a, b), (b, a)):
        if x[0] == "dec" and y == "DOUBLE":
            return "DOUBLE"
        if x[0] == "dec" and y == "BIGINT":
            return ("dec", min(max(x[1] - x[2], 19) + x[2], _DIGITS), x[2])
    if a[0] == b[0] == "dec":
        scale = max(a[2], b[2])
        return ("dec", max(a[1] - a[2], b[1] - b[2]) + scale, scale)
    if a[0] == b[0] == "list":
        return ("list", _merge(a[1], b[1]))
    if a[0] == b[0] == "map":
        return ("map", _merge(a[1], b[1]), _merge(a[2], b[2]))
    if a[0] == b[0] == "struct":
        names = list(dict.fromkeys([n for n, _ in a[1]] + [n for n, _ in b[1]]))
        one, two = dict(a[1]), dict(b[1])
        return ("struct", tuple((n, _merge(one.get(n), two.get(n))) for n in names))
    raise Unfit(f"a list cannot have both {_name(a)} and {_name(b)} in it")


def micros(v):
    """The microseconds since 1970 of a date or a datetime. With a time zone they count in UTC."""
    if not isinstance(v, datetime.datetime):
        return (v.toordinal() - _DAY) * 86400000000
    if v.tzinfo is not None:
        v = v.astimezone(datetime.timezone.utc).replace(tzinfo=None)
    return (v - _EPOCH) // datetime.timedelta(microseconds=1)


def days_of(v):
    """The days and the microseconds of a timedelta. Both have the same sign, which Python does not mind."""
    days, rest = v.days, v.seconds * 1000000 + v.microseconds
    return (days + 1, rest - 86400000000) if days < 0 and rest else (days, rest)


def _name(t):
    if t is None:
        return "VARCHAR"
    if isinstance(t, str):
        return t
    if t[0] == "dec":
        return f"DECIMAL({min(t[1], _DIGITS)},{t[2]})"
    if t[0] == "list":
        return _name(t[1]) + "[]"
    if t[0] == "map":
        return f"MAP({_name(t[1])}, {_name(t[2])})"
    return "STRUCT(" + ", ".join('"' + n.replace('"', '""') + '" ' + _name(x) for n, x in t[1]) + ")"


def _inside(t, s):
    """How a value is written in a list, a struct or a map."""
    return _quoted(s) if t in _TEXTS else s


_TEXTS = {"VARCHAR", "BLOB", "DATE", "TIME", "TIMESTAMP", "TIMESTAMP WITH TIME ZONE", "INTERVAL"}


def _written(v):
    """The type of a value, and how it is written so that a cast to the type gives it back. Text is as it is."""
    v = _plain(v)
    if v is None:
        return None, "NULL"
    if isinstance(v, bool):
        return "BOOLEAN", "true" if v else "false"
    if isinstance(v, int):
        if not -(1 << 63) <= v < 1 << 63:
            # As in SQL, where such a number is a DECIMAL.
            if abs(v) >= 10**_DIGITS:
                raise Unfit(f"{v} has more digits than the {_DIGITS} that a DECIMAL has room for")
            return ("dec", len(str(abs(int(v)))), 0), str(int(v))
        return "BIGINT", str(int(v))
    if isinstance(v, float):
        return "DOUBLE", repr(float(v))
    if isinstance(v, str):
        return "VARCHAR", str(v)
    if isinstance(v, decimal.Decimal):
        w, s = _decimal(v)
        if w > _DIGITS:
            raise Unfit(f"{v} has more digits than the {_DIGITS} that a DECIMAL has room for")
        return ("dec", w, s), format(v, "f")
    if isinstance(v, datetime.datetime):
        if v.tzinfo is not None:
            return "TIMESTAMP WITH TIME ZONE", v.astimezone(datetime.timezone.utc).isoformat(" ")
        return "TIMESTAMP", v.isoformat(" ")
    if isinstance(v, datetime.date):
        return "DATE", v.isoformat()
    if isinstance(v, datetime.time):
        if v.tzinfo is not None:
            raise Unfit("there is no type for a time with a time zone and without a date")
        return "TIME", v.isoformat()
    if isinstance(v, datetime.timedelta):
        return "INTERVAL", "{} days {} microseconds".format(*days_of(v))
    if isinstance(v, (bytes, bytearray, memoryview)):
        digits = bytes(v).hex()
        return "BLOB", "".join(["\\x" + digits[i : i + 2] for i in range(0, len(digits), 2)])
    if isinstance(v, uuid.UUID):
        return "VARCHAR", str(v)
    if isinstance(v, (list, tuple, set, frozenset)):
        kind, out = None, []
        for x in v:
            t, s = _written(x)
            kind = _merge(kind, t)
            out.append(_inside(t, s))
        return ("list", kind), "[" + ", ".join(out) + "]"
    if isinstance(v, dict):
        kinds, out = [], []
        if not is_struct(v):
            key = value = None
            for n, x in v.items():
                (a, k), (b, s) = _written(n), _written(x)
                if a is None:
                    raise Unfit("the keys of a MAP cannot be NULL")
                key, value = _merge(key, a), _merge(value, b)
                out.append(_inside(a, k) + "=" + _inside(b, s))
            return ("map", key, value), "{" + ", ".join(out) + "}"
        for n, x in v.items():
            t, s = _written(x)
            kinds.append((n, t))
            out.append(_quoted(n) + ": " + _inside(t, s))
        return ("struct", tuple(kinds)), "{" + ", ".join(out) + "}"
    raise Unfit(f"there is no type for a value of the Python type {type(v).__name__}")


def is_struct(v):
    """A dict is a STRUCT if all its keys are text, and otherwise a MAP."""
    return bool(v) and all([isinstance(n, str) for n in v])


def bind(q, name, v):
    v = _plain(v)
    if v is None:
        return C.bduck_bind_null(q, name)
    if isinstance(v, bool):
        return C.bduck_bind_bool(q, name, v)
    if isinstance(v, float):
        return C.bduck_bind_double(q, name, v)
    if isinstance(v, (bytes, bytearray, memoryview)):
        v = bytes(v)
        return C.bduck_bind_blob(q, name, v, len(v))
    kind, text = _written(v)
    if kind == "BIGINT":
        return C.bduck_bind_int64(q, name, int(v))
    b = text.encode()
    if kind == "VARCHAR":
        return C.bduck_bind_text(q, name, b, len(b))
    return C.bduck_bind_as(q, name, _name(kind).encode(), b)


# ---- Results


def _view(p, n, kind):
    """`n` values of a C type at an address."""
    return memoryview((kind * n).from_address(p)).cast("B") if n else memoryview(b"")


def nulls(a):
    """One byte for each row, 1 if there is a value, or None if there is one in every row."""
    if a.n_buffers == 0 or not a.buffers[0]:
        return None
    raw = ctypes.string_at(a.buffers[0], (a.length + 7) // 8)
    # The digits of the bitmap as one number are the rows, from the last to the first.
    digits = bin(int.from_bytes(raw, "little") | 1 << len(raw) * 8)[3:].encode()
    return digits[::-1][: a.length].translate(_ONES)


_ONES = bytes.maketrans(b"01", b"\0\1")


def numbers(a, code, size, i=1):
    return memoryview(ctypes.string_at(a.buffers[i], a.length * size)).cast(code)


def texts(a, blobs=False):
    ends = memoryview(ctypes.string_at(a.buffers[1], (a.length + 1) * 4)).cast("i").tolist()
    all_ = ctypes.string_at(a.buffers[2], ends[-1])
    if blobs:
        return [all_[x:y] for x, y in zip(ends, ends[1:])]
    if all_.isascii():
        s = all_.decode("ascii")
        return [s[x:y] for x, y in zip(ends, ends[1:])]
    return [all_[x:y].decode("utf-8", "replace") for x, y in zip(ends, ends[1:])]


def spans(a):
    """INTERVALs as days and microseconds. A month is 30 days, as when SQL compares them."""
    raw = memoryview(ctypes.string_at(a.buffers[1], a.length * 16))
    months, days = raw.cast("i")[::4].tolist(), raw.cast("i")[1::4].tolist()
    return [m * 30 + d for m, d in zip(months, days)], [x // 1000 for x in raw.cast("q")[1::2].tolist()]


def zone(f):
    """The time zone of a format such as `tsu:Asia/Kolkata`."""
    try:
        return zoneinfo.ZoneInfo(f[4:])
    except (zoneinfo.ZoneInfoNotFoundError, ValueError, OSError):
        return datetime.timezone.utc


def column(a, s):
    """The rows of an Arrow array as a list of Python values."""
    f = s.format.decode()
    n = a.length
    if f == "n":
        return [None] * n
    if f == "l":
        out = numbers(a, "q", 8).tolist()
    elif f == "g":
        out = numbers(a, "d", 8).tolist()
    elif f == "u":
        out = texts(a)
    elif f == "z":
        out = texts(a, True)
    elif f == "b":
        raw = ctypes.string_at(a.buffers[1], (n + 7) // 8)
        out = [raw[i >> 3] >> (i & 7) & 1 == 1 for i in range(n)]
    elif f == "tdD":
        day = datetime.date.fromordinal
        out = _each(numbers(a, "i", 4).tolist(), nulls(a), lambda x: day(x + _DAY))
    elif f == "tsu:":
        step = datetime.timedelta
        out = _each(numbers(a, "q", 8).tolist(), nulls(a), lambda x: _EPOCH + step(microseconds=x))
    elif f[:4] == "tsu:":
        z, step, utc = zone(f), datetime.timedelta, _EPOCH.replace(tzinfo=datetime.timezone.utc)
        out = _each(numbers(a, "q", 8).tolist(), nulls(a), lambda x: (utc + step(microseconds=x)).astimezone(z))
    elif f == "ttu":
        def clock(x):
            return datetime.time(x // 3600000000, x // 60000000 % 60, x // 1000000 % 60, x % 1000000)
        out = _each(numbers(a, "q", 8).tolist(), nulls(a), clock, "Python has no time 24:00:00")
    elif f == "tin":
        out = _each(zip(*spans(a)), nulls(a), lambda x: datetime.timedelta(x[0], 0, x[1]), "Python has only intervals up to 999999999 days")
    elif f[0] == "d":
        scale = -int(f.split(",")[1])
        exact = decimal.Context(prec=40)
        raw = memoryview(ctypes.string_at(a.buffers[1], n * 16))
        whole = raw.cast("q")[::2].tolist()
        if int(f[2:].split(",")[0]) > 18:
            # The upper half has the sign.
            whole = [x << 64 | y for x, y in zip(raw.cast("q")[1::2].tolist(), raw.cast("Q")[::2].tolist())]
        out = [decimal.Decimal(x).scaleb(scale, exact) for x in whole]
    elif f == "+l":
        ends = memoryview(ctypes.string_at(a.buffers[1], (n + 1) * 4)).cast("i").tolist()
        items = column(a.children[0].contents, s.children[0].contents)
        out = [items[x:y] for x, y in zip(ends, ends[1:])]
    elif f == "+m":
        ends = memoryview(ctypes.string_at(a.buffers[1], (n + 1) * 4)).cast("i").tolist()
        pairs, types = a.children[0].contents, s.children[0].contents
        keys, items = (column(pairs.children[i].contents, types.children[i].contents) for i in (0, 1))
        # Lists and dicts cannot be keys in Python, so a map with such keys is a list of pairs.
        make = list if types.children[0].contents.format[:1] == b"+" else dict
        out = [make(zip(keys[x:y], items[x:y])) for x, y in zip(ends, ends[1:])]
    elif f == "+s":
        kids = [s.children[i].contents for i in range(s.n_children)]
        names = [k.name.decode() for k in kids]
        parts = [column(a.children[i].contents, k) for i, k in enumerate(kids)]
        out = [dict(zip(names, row)) for row in zip(*parts)] if parts else [{} for _ in range(n)]
    else:
        raise ValueError(f"there is no Python type for the Arrow format {f}")
    ok = nulls(a)
    if ok is not None:
        out = [x if y else None for x, y in zip(out, ok)]
    return out


def _each(xs, ok, make, limits="Python has only dates from the year 1 to 9999"):
    """Dates have few different values, so each is made once. A NULL is any number."""
    known = {}
    out = []
    for i, x in enumerate(xs):
        v = known.get(x)
        if v is None:
            if ok is not None and not ok[i]:
                out.append(None)
                continue
            try:
                v = make(x)
            except (OverflowError, ValueError):
                raise OverflowError(limits + "; use CAST(x AS VARCHAR) in the query for others") from None
            if len(known) < 100000:
                known[x] = v
        out.append(v)
    return out
