"""Tables of the program for the database: DataFrames, and whatever hands out Arrow arrays."""

import array
import ctypes
import struct
from ctypes import POINTER, c_void_p

from . import _values
from ._library import ArrowArray, ArrowArrayStream, ArrowSchema, stream_in, take
from ._values import Unfit

# ---- Arrow arrays made here

_alive = {}  # What the arrays and schemas point to, by where they are.
_numbers = iter(range(1, 1 << 62))


def _drop(p):
    """Releases what was made here, and what is inside it."""
    x = p.contents
    for i in range(x.n_children):
        kid = x.children[i]
        if kid.contents.release:
            kid.contents.release(kid)
    if x.dictionary:
        kid = ctypes.cast(x.dictionary, type(p))
        if kid.contents.release:
            kid.contents.release(kid)
    _alive.pop(x.private_data, None)
    x.release = type(x.release)()


_drop_array = dict(ArrowArray._fields_)["release"](_drop)
_drop_schema = dict(ArrowSchema._fields_)["release"](_drop)


class Part:
    """An array with its type: the format, the buffers, and the parts inside it."""

    def __init__(self, format, length, buffers, nulls=0, kids=(), words=None):
        self.format, self.length, self.buffers, self.nulls, self.kids, self.words = format, length, buffers, nulls, kids, words

    def schema(self, name=""):
        s = ArrowSchema()
        kids = [k.schema(n) for n, k in self.kids]
        s.format, s.name, s.flags, s.n_children = self.format.encode(), name.encode(), 2, len(kids)
        s.release = _drop_schema
        return _tie(s, kids, self.words and self.words.schema(), ())

    def array(self):
        a = ArrowArray()
        kids = [k.array() for _, k in self.kids]
        a.length, a.null_count, a.n_children, a.n_buffers = self.length, self.nulls, len(kids), len(self.buffers)
        at = (c_void_p * max(1, len(self.buffers)))(*[_address(b) for b in self.buffers])
        a.buffers = at
        a.release = _drop_array
        return _tie(a, kids, self.words and self.words.array(), (at, self.buffers))


def _tie(x, kids, words, more):
    kind = POINTER(type(x))
    list_ = (kind * max(1, len(kids)))(*[ctypes.pointer(k) for k in kids])
    x.children = list_
    if words:
        x.dictionary = ctypes.addressof(words)
    x.private_data = next(_numbers)
    _alive[x.private_data] = (kids, words, list_, more)
    return x


def _address(b):
    if b is None:
        return None
    if hasattr(b, "ctypes"):
        return b.ctypes.data
    if isinstance(b, array.array):
        return b.buffer_info()[0]
    return ctypes.cast(b, c_void_p).value  # bytes


# ---- Python values


def _bits(xs):
    """A bitmap, the first value in the lowest bit."""
    text = "".join(["1" if x else "0" for x in xs])[::-1]
    return int(text or "0", 2).to_bytes(len(text) // 8 + 1, "little")


def _known(xs):
    n = sum(x is None for x in xs)
    return (_bits([x is not None for x in xs]) if n else None), n


def _part(xs, kind):
    """A list of Python values, all of the type `kind` or None, see `_values._written`."""
    ok, nulls = _known(xs)
    n = len(xs)
    if kind is None:
        return Part("n", n, [], n)
    if isinstance(kind, tuple):
        if kind[0] == "dec":
            w, s = kind[1:]
            if w > 38:
                raise Unfit("DECIMAL has at most 38 digits")
            data = b"".join([(0 if x is None else _units(x, s)).to_bytes(16, "little", signed=True) for x in xs])
            return Part(f"d:{w},{s}", n, [ok, data or bytes(16)], nulls)
        if kind[0] == "list":
            ends = [0]
            for x in xs:
                ends.append(ends[-1] + (0 if x is None else len(x)))
            flat = [_plain(y) for x in xs if x is not None for y in x]
            return Part("+L", n, [ok, array.array("q", ends)], nulls, [("item", _part(flat, kind[1]))])
        if kind[0] == "map":
            ends = [0]
            for x in xs:
                ends.append(ends[-1] + (0 if x is None else len(x)))
            keys = [_plain(k) for x in xs if x is not None for k in x]
            items = [_plain(y) for x in xs if x is not None for y in x.values()]
            pairs = Part("+s", len(keys), [None], 0, [("key", _part(keys, kind[1])), ("value", _part(items, kind[2]))])
            return Part("+m", n, [ok, array.array("i", ends)], nulls, [("entries", pairs)])
        kids = [(name, _part([None if x is None else _plain(x.get(name)) for x in xs], t)) for name, t in kind[1]]
        return Part("+s", n, [ok], nulls, kids)
    if kind == "BOOLEAN":
        return Part("b", n, [ok, _bits(xs)], nulls)
    if kind == "BIGINT":
        return Part("l", n, [ok, array.array("q", [x or 0 for x in xs])], nulls)
    if kind == "DOUBLE":
        return Part("g", n, [ok, array.array("d", [0.0 if x is None else float(x) for x in xs])], nulls)
    if kind == "DATE":
        return Part("tdD", n, [ok, array.array("i", [0 if x is None else x.toordinal() - _values._DAY for x in xs])], nulls)
    if kind == "TIME":
        return Part("ttu", n, [ok, array.array("q", [0 if x is None else ((x.hour * 60 + x.minute) * 60 + x.second) * 1000000 + x.microsecond for x in xs])], nulls)
    if kind == "INTERVAL":
        parts = [(0, 0) if x is None else _values.days_of(x) for x in xs]
        data = b"".join([struct.pack("=iiq", 0, days, micros * 1000) for days, micros in parts])
        return Part("tin", n, [ok, data or bytes(16)], nulls)
    if kind in ("TIMESTAMP", "TIMESTAMP WITH TIME ZONE"):
        return Part("tsu:" if kind == "TIMESTAMP" else "tsu:UTC", n, [ok, array.array("q", [0 if x is None else _values.micros(x) for x in xs])], nulls)
    blobs = kind == "BLOB"
    raw = [b"" if x is None else bytes(x) if blobs else str(x).encode() for x in xs]
    ends = [0]
    for b in raw:
        ends.append(ends[-1] + len(b))
    return Part("Z" if blobs else "U", n, [ok, array.array("q", ends), b"".join(raw)], nulls)


def _units(x, scale):
    return int(x.scaleb(scale, _values.EXACT)) if hasattr(x, "scaleb") else int(x) * 10**scale


def _plain(x):
    x = _values._plain(x)
    # pandas writes a value that is missing as NaN, whatever the others are.
    return None if x is None or (isinstance(x, float) and x != x) else x


def _small(xs):
    xs = [x for x in xs if x is not None]
    return not xs or (min(xs) >= -(1 << 63) and max(xs) < 1 << 63)


def _from_values(xs):
    xs = [_plain(x) for x in xs]
    kind = None
    # Most columns have values of one type, which can be told without looking at each.
    kinds = {type(x) for x in xs}
    if kinds <= {str, type(None)}:
        kind = "VARCHAR" if str in kinds else None
    elif kinds <= {int, type(None)} and _small(xs):
        kind = "BIGINT"
    else:
        for x in xs:
            kind = _values._merge(kind, _values._written(x)[0])
    return _part(xs, kind)


# ---- numpy and pandas

_FORMATS = {"i1": "c", "u1": "C", "i2": "s", "u2": "S", "i4": "i", "u4": "I", "i8": "l", "u8": "L", "f2": "e", "f4": "f", "f8": "g"}


def _from_numpy(x, missing=None):
    """A numpy array as it is. Only booleans and what is not in one piece are copied. NaN and NaT are NULL."""
    import numpy as np

    if x.ndim != 1:
        raise Unfit(f"a column has one dimension, and this has {x.ndim}")
    kind, rows = x.dtype.kind, len(x)
    if kind not in "biufMm":
        return _from_values(x.tolist())
    if kind != "b":
        x = np.require(x.astype(x.dtype.newbyteorder("=")) if not x.dtype.isnative else x, requirements=["C", "A"])
    if missing is None and kind == "f":
        missing = np.isnan(x)
    if kind in "Mm":
        missing = np.isnat(x)
        unit = np.datetime_data(x.dtype)
        if kind == "m" and unit[0] in "YM":
            raise Unfit("numpy's months and years cannot become an INTERVAL; write them in SQL")
        if unit not in (("s", 1), ("ms", 1), ("us", 1), ("ns", 1)):
            x = x.astype("datetime64[us]" if kind == "M" else "timedelta64[us]")
        unit = np.datetime_data(x.dtype)[0][0]
        format = f"ts{unit}:" if kind == "M" else f"tD{unit}"
    elif kind == "b":
        format, x = "b", np.packbits(x, bitorder="little")
    else:
        format = _FORMATS.get(x.dtype.str[1:])
        if format is None:
            raise Unfit(f"there is no type for numpy's {x.dtype}")
    nulls = 0 if missing is None else int(missing.sum())
    return Part(format, rows, [np.packbits(~missing, bitorder="little") if nulls else None, x], nulls)


def _from_pandas(s):
    """A pandas Series, without pyarrow."""
    import numpy as np
    import pandas as pd

    t = s.dtype
    if isinstance(t, pd.CategoricalDtype):
        codes = s.cat.codes.to_numpy()
        part = _from_numpy(codes, codes < 0)
        part.words = _from_pandas(s.cat.categories.to_series())
        return part
    if isinstance(t, pd.DatetimeTZDtype):
        part = _from_numpy(s.dt.tz_convert("UTC").dt.tz_localize(None).to_numpy())
        part.format += "UTC"
        return part
    elif isinstance(t, np.dtype):
        pass
    elif t.kind in "biuf":
        missing = s.isna().to_numpy()
        return _from_numpy(s.to_numpy(dtype=t.numpy_dtype, na_value=t.numpy_dtype.type(0)), missing)
    else:
        return _from_values(s.tolist())
    return _from_numpy(s.to_numpy())


# ---- Whole tables


def _module(x):
    return type(x).__module__.split(".")[0]


def is_table(x):
    """Whether a query can read this variable."""
    if isinstance(x, type) or not (hasattr(x, "__arrow_c_stream__") or hasattr(x, "__arrow_c_array__")):
        return False
    return type(x).__name__ not in ("Series", "ChunkedArray", "Array", "Index")


def _of_parts(parts, rows):
    whole = Part("+s", rows, [None], 0, parts)
    return stream_in(whole.schema(), [whole.array()] if rows else [])


def _columns(items):
    parts, rows = [], None
    for name, x in items:
        try:
            if _module(x) == "pandas":
                part = _from_pandas(x)
            elif _module(x) == "numpy":
                part = _from_numpy(x)
            else:
                part = _from_values(x)
        except Unfit as e:
            raise Unfit(f'column "{name}": {e}') from None
        if rows is not None and part.length != rows:
            raise Unfit(f'column "{name}" has {part.length} rows, and the ones before it have {rows}')
        rows = part.length
        parts.append((name, part))
    if not parts:
        raise Unfit("a table needs at least one column")
    return _of_parts(parts, rows)


def stream(x):
    """The rows of `x` as an Arrow stream."""
    if _module(x) == "pandas" and hasattr(x, "columns"):
        # The database gives numbers to names that are there twice.
        names = [str(n) for n in x.columns]
        try:
            import pyarrow
        except ImportError:
            return _columns([(n, x.iloc[:, i]) for i, n in enumerate(names)])
        if not names:
            raise Unfit("a table needs at least one column")
        arrays = []
        for i, n in enumerate(names):
            try:
                arrays.append(pyarrow.Array.from_pandas(x.iloc[:, i]))
            except (pyarrow.ArrowException, OverflowError) as e:
                raise Unfit(f'column "{n}": {e}') from None
        x = pyarrow.Table.from_arrays(arrays, names=names)
    if hasattr(x, "__arrow_c_stream__"):
        return take(x.__arrow_c_stream__(), ArrowArrayStream)
    if hasattr(x, "__arrow_c_array__"):
        schema, one = x.__arrow_c_array__()
        return stream_in(take(schema, ArrowSchema), [take(one, ArrowArray)])
    if isinstance(x, dict):
        return _columns([(str(n), y) for n, y in x.items()])
    raise Unfit(f"a value of the type {type(x).__name__} is not a table; a DataFrame is, an Arrow table, or a dict with a list for each column")
