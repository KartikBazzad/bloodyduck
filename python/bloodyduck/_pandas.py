"""Results as pandas DataFrames, without pyarrow."""

import ctypes

from . import _values


def _array(a, s, np):
    """An Arrow array as a numpy array. NULL is NaN, NaT or None."""
    f = s.format.decode()
    n = a.length
    ok = _values.nulls(a)
    ok = None if ok is None else np.frombuffer(ok, dtype=np.uint8).astype(bool)
    def copy(kind, size):
        return np.frombuffer(ctypes.string_at(a.buffers[1], n * size), dtype=kind)
    if f == "l":
        x = copy(np.int64, 8)
        if ok is not None:
            x = x.astype(np.float64)
            x[~ok] = np.nan
        return x
    if f == "g":
        x = copy(np.float64, 8)
        if ok is not None:
            x = x.copy()
            x[~ok] = np.nan
        return x
    if f == "b" and ok is None:
        bits = np.frombuffer(ctypes.string_at(a.buffers[1], (n + 7) // 8), dtype=np.uint8)
        return np.unpackbits(bits, count=n, bitorder="little").astype(bool)
    if f == "tin":
        days, micros = _values.spans(a)
        x = np.array(days, dtype=np.int64) * 86400000000 + np.array(micros, dtype=np.int64)
        x = x.astype("timedelta64[us]")
        if ok is not None:
            x[~ok] = np.timedelta64("NaT")
        return x
    if f == "tdD" or f[:4] == "tsu:":
        x = copy(np.int32, 4).astype(np.int64) * 86400000000 if f == "tdD" else copy(np.int64, 8)
        x = x.astype("datetime64[us]")
        if ok is not None:
            x = x.copy()
            x[~ok] = np.datetime64("NaT")
        return x
    if f[0] == "d":
        # As in DuckDB, a DECIMAL is a float here. fetchall() and arrow() are exact.
        w, scale = f[2:].split(",")
        low, high = np.frombuffer(ctypes.string_at(a.buffers[1], n * 16), dtype=np.int64).reshape(-1, 2).T
        x = low.astype(np.float64)
        if int(w) > 18:
            # What needs more than 64 bits has the rest of them in the upper half.
            x = np.where(high == low >> 63, x, high * 2.0**64 + low.astype(np.uint64))
        x = x / 10.0 ** int(scale)
        if ok is not None:
            x[~ok] = np.nan
        return x
    out = np.empty(n, dtype=object)
    out[:] = _values.column(a, s)
    return out


def frame(cursor):
    import numpy as np
    import pandas as pd

    s = cursor._shape
    kids = [s.children[i].contents for i in range(s.n_children)]
    names = cursor.columns
    parts = [[] for _ in kids]
    for a in cursor._batches():
        for i, k in enumerate(kids):
            parts[i].append(_array(a.children[i].contents, k, np))
    kinds = {"l": np.int64, "g": np.float64, "b": bool, "tdD": "datetime64[us]", "tsu:": "datetime64[us]", "tin": "timedelta64[us]"}
    columns = {}
    for i, k in enumerate(kids):
        f = k.format.decode()
        empty = np.empty(0, dtype=kinds.get(f[:4], np.float64 if f[0] == "d" else object))
        columns[i] = pd.Series(np.concatenate(parts[i]) if parts[i] else empty)
        if f[:4] == "tsu:" and f[4:]:
            columns[i] = columns[i].dt.tz_localize("UTC").dt.tz_convert(_values.zone(f))
    df = pd.DataFrame(columns)
    df.columns = names
    return df
