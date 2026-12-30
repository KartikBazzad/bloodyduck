"""The C library, as lib/bloodyduck.h describes it, for ctypes."""

import ctypes
import os
import sys
from ctypes import CFUNCTYPE, POINTER, Structure, c_char_p, c_double, c_int, c_int64, c_size_t, c_uint, c_void_p


class ArrowSchema(Structure):
    pass


ArrowSchema._fields_ = [
    ("format", c_char_p), ("name", c_char_p), ("metadata", c_char_p), ("flags", c_int64), ("n_children", c_int64),
    ("children", POINTER(POINTER(ArrowSchema))), ("dictionary", c_void_p),
    ("release", CFUNCTYPE(None, POINTER(ArrowSchema))), ("private_data", c_void_p),
]


class ArrowArray(Structure):
    pass


ArrowArray._fields_ = [
    ("length", c_int64), ("null_count", c_int64), ("offset", c_int64), ("n_buffers", c_int64), ("n_children", c_int64),
    ("buffers", POINTER(c_void_p)), ("children", POINTER(POINTER(ArrowArray))), ("dictionary", c_void_p),
    ("release", CFUNCTYPE(None, POINTER(ArrowArray))), ("private_data", c_void_p),
]


class ArrowArrayStream(Structure):
    _fields_ = [("get_schema", c_void_p), ("get_next", c_void_p), ("get_last_error", c_void_p),
                ("release", CFUNCTYPE(None, c_void_p)), ("private_data", c_void_p)]


def _find():
    name = "libbloodyduck.dylib" if sys.platform == "darwin" else "libbloodyduck.so"
    here = os.path.dirname(os.path.abspath(__file__))
    # In the repository it is where tools/build-lib.sh puts it.
    for path in (os.environ.get("BLOODYDUCK_LIBRARY"), os.path.join(here, name), os.path.join(here, "..", "..", "bin", name)):
        if path and os.path.exists(path):
            return path
    raise ImportError(f"{name} is not there. This package has it for macOS on Apple silicon, and for Linux")


C = ctypes.CDLL(_find())

for name, result, *args in (
    ("version", c_char_p),
    ("open", c_int, c_char_p, c_uint, POINTER(c_void_p)),
    ("close", None, c_void_p),
    ("error", c_char_p, c_void_p),
    ("interrupt", None, c_void_p),
    ("register", c_int, c_void_p, c_char_p, c_void_p),
    ("unregister", c_int, c_void_p, c_char_p),
    ("prepare", c_int, c_void_p, c_char_p, POINTER(c_void_p)),
    ("parameters", c_int, c_void_p),
    ("parameter_name", c_char_p, c_void_p, c_int),
    ("missing", c_char_p, c_void_p, c_int),
    ("bind_table", c_int, c_void_p, c_char_p, c_void_p),
    ("bind_null", c_int, c_void_p, c_char_p),
    ("bind_bool", c_int, c_void_p, c_char_p, c_int),
    ("bind_int64", c_int, c_void_p, c_char_p, c_int64),
    ("bind_double", c_int, c_void_p, c_char_p, c_double),
    ("bind_text", c_int, c_void_p, c_char_p, c_char_p, c_size_t),
    ("bind_blob", c_int, c_void_p, c_char_p, c_char_p, c_size_t),
    ("bind_as", c_int, c_void_p, c_char_p, c_char_p, c_char_p),
    ("start", c_int, c_void_p),
    ("query_error", c_char_p, c_void_p),
    ("changed", c_int64, c_void_p),
    ("finish", None, c_void_p),
    ("columns", c_int, c_void_p),
    ("column_name", c_char_p, c_void_p, c_int),
    ("column_type", c_char_p, c_void_p, c_int),
    ("schema", c_int, c_void_p, POINTER(ArrowSchema)),
    ("batch", c_int, c_void_p, POINTER(ArrowArray)),
    ("stream", c_int, c_void_p, POINTER(ArrowArrayStream)),
):
    f = getattr(C, "bduck_" + name)
    f.restype, f.argtypes = result, args


# ---- PyCapsules, in which Python packages hand Arrow data to each other

_api = ctypes.pythonapi
_destroy = ctypes.PYFUNCTYPE(None, c_void_p)
_api.PyCapsule_New.restype, _api.PyCapsule_New.argtypes = ctypes.py_object, [c_void_p, c_char_p, _destroy]
_api.PyCapsule_IsValid.restype, _api.PyCapsule_IsValid.argtypes = c_int, [c_void_p, c_char_p]
_api.PyCapsule_GetPointer.restype, _api.PyCapsule_GetPointer.argtypes = c_void_p, [c_void_p, c_char_p]
_kept = {}  # What the capsules point to.


def _destructor(name, kind):
    def destroy(capsule):
        # Whoever took the data has marked it as released.
        p = _api.PyCapsule_GetPointer(capsule, name)
        it = _kept.pop(p, None)
        if it is not None and it.release:
            it.release(p if kind is ArrowArrayStream else ctypes.byref(it))
    return _destroy(destroy)


_names = {ArrowSchema: b"arrow_schema", ArrowArray: b"arrow_array", ArrowArrayStream: b"arrow_array_stream"}
_destructors = {kind: _destructor(name, kind) for kind, name in _names.items()}


def capsule(it):
    """Puts a schema or a stream into a capsule, which frees it if nobody takes it."""
    p = ctypes.addressof(it)
    _kept[p] = it
    return _api.PyCapsule_New(p, _names[type(it)], _destructors[type(it)])


def take(capsule, kind):
    """Takes a schema, an array or a stream out of a capsule. It belongs to the caller then."""
    p = _api.PyCapsule_GetPointer(id(capsule), _names[kind])
    it = kind()
    ctypes.memmove(ctypes.addressof(it), p, ctypes.sizeof(kind))
    # That it has no release() any more tells the capsule that it is gone.
    ctypes.memset(p + kind.release.offset, 0, ctypes.sizeof(c_void_p))
    return it


_get_schema = CFUNCTYPE(c_int, c_void_p, c_void_p)
_get_error = CFUNCTYPE(c_void_p, c_void_p)
_drop_stream = CFUNCTYPE(None, c_void_p)


def stream_in(schema, arrays):
    """A stream that hands out these arrays."""
    arrays = list(arrays)
    s = ArrowArrayStream()

    def move(it, to):
        ctypes.memmove(to, ctypes.addressof(it), ctypes.sizeof(it))
        ctypes.memset(ctypes.addressof(it) + type(it).release.offset, 0, ctypes.sizeof(c_void_p))
        return 0

    def get_next(_, to):
        if arrays:
            return move(arrays.pop(0), to)
        ctypes.memset(to, 0, ctypes.sizeof(ArrowArray))
        return 0

    def drop(p):
        for it in [schema, *arrays]:
            if it.release:
                it.release(ctypes.byref(it))
        ctypes.memset(p + ArrowArrayStream.release.offset, 0, ctypes.sizeof(c_void_p))

    calls = _get_schema(lambda _, to: move(schema, to)), _get_schema(get_next), _get_error(lambda _: None), _drop_stream(drop)
    s.get_schema, s.get_next, s.get_last_error = [ctypes.cast(f, c_void_p) for f in calls[:3]]
    s.release = calls[3]
    s.calls = calls  # They have to live as long as the stream.
    return s
