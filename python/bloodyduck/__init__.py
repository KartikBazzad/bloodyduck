"""BloodyDuck, an analytical SQL database in your program.

    import bloodyduck

    con = bloodyduck.connect("birds.db")          # or connect(), for a database in memory
    con.execute("create table birds as from 'birds.csv'")
    for species, n in con.execute("select species, count(*) from birds where day > ? group by all", [day]):
        print(species, n)
    df = con.execute("from birds").df()           # needs pandas

https://kartikbazzad.github.io/bloodyduck/
"""

import ctypes
import itertools
import os
import inspect
import signal
import sys
import threading
import weakref

from . import _tables, _values
from ._library import C, ArrowArray, ArrowArrayStream, ArrowSchema, capsule

__version__ = C.bduck_version().decode()
__all__ = ["connect", "Connection", "Cursor", "Error"]

# Python's common interface for databases, PEP 249.
apilevel = "2.0"
threadsafety = 2
paramstyle = "qmark"


class Warning(Exception):
    pass


class Error(Exception):
    """What the database refuses, with its reason."""


class InterfaceError(Error):
    """A mistake in how this package is used."""


class DatabaseError(Error):
    pass


class DataError(DatabaseError):
    """A value does not fit."""


class OperationalError(DatabaseError):
    """Something outside of the query went wrong: a file, the memory, or somebody stopped it."""


class IntegrityError(DatabaseError):
    pass


class InternalError(DatabaseError):
    pass


class ProgrammingError(DatabaseError):
    """The query is wrong."""


class NotSupportedError(DatabaseError):
    pass


_KINDS = {
    "Parser": ProgrammingError, "Binder": ProgrammingError, "Catalog": ProgrammingError, "TransactionContext": ProgrammingError,
    "Conversion": DataError, "Out of Range": DataError, "Invalid Input": DataError, "Constraint": IntegrityError,
    "IO": OperationalError, "Conflict": OperationalError, "Connection": OperationalError, "Out of Memory": OperationalError, "Internal": InternalError,
}


def _error(raw):
    s = raw.decode("utf-8", "replace")
    if s == "Interrupted":
        return OperationalError(s)
    if s.startswith("Not implemented"):
        return NotSupportedError(s)
    return _KINDS.get(s.split(" Error:")[0], DatabaseError)(s)


# ---- Ctrl-C


class _Watch:
    """While a query runs in the main thread, Python cannot react to Ctrl-C. But it writes every signal into a
    pipe if it is asked to, and a thread that reads from there can stop the query."""

    def __init__(self):
        self.running = None
        self.before = -1
        self.pid = 0

    def _begin(self):
        self.out, self.into = os.pipe()
        os.set_blocking(self.into, False)
        self.pid = os.getpid()
        threading.Thread(target=self._look, args=(self.out,), daemon=True, name="bloodyduck Ctrl-C").start()

    def _look(self, out):
        while True:
            for b in os.read(out, 64):
                db = self.running
                if b == signal.SIGINT and db is not None:
                    C.bduck_interrupt(db)
                # Whoever wanted to know about signals before still does.
                if self.before >= 0:
                    try:
                        os.write(self.before, bytes([b]))
                    except OSError:
                        pass

    def call(self, db, f, *args):
        if threading.current_thread() is not threading.main_thread() or not callable(signal.getsignal(signal.SIGINT)) or self.running is not None:
            return f(*args)
        if self.pid != os.getpid():
            self._begin()
        self.before = signal.set_wakeup_fd(self.into, warn_on_full_buffer=False)
        self.running = db
        try:
            return f(*args)
        finally:
            self.running = None
            signal.set_wakeup_fd(self.before)


_watch = _Watch()


# ---- Databases


def connect(database=":memory:", read_only=False):
    """Opens a database file, which is made when something is first saved in it. Without a name it is in memory."""
    return Connection(database, read_only)


class Connection:
    """An open database. Threads can share it, and its statements run one after the other."""

    def __init__(self, database=":memory:", read_only=False):
        self._db = None
        path = os.fspath(database)
        path = os.fsencode("" if path == ":memory:" else path)
        db = ctypes.c_void_p()
        if C.bduck_open(path, 1 if read_only else 0, ctypes.byref(db)):
            e = _error(C.bduck_error(db))
            C.bduck_close(db)
            raise e
        self._db = db
        self._pid = os.getpid()
        self._cursors = weakref.WeakSet()

    def _open(self):
        if self._db is None:
            raise InterfaceError("the database is closed")
        if self._pid != os.getpid():
            raise InterfaceError("the database was opened before this process was forked; open it again here")
        return self._db

    def cursor(self):
        """Runs queries. Each has the result of its last one, so use several to read results side by side."""
        self._open()
        return Cursor(self)

    def execute(self, sql, parameters=None):
        """Runs one or more statements, and gives a cursor with the result of the last. `parameters` is a list with a
        value for each ? or $1, or a dict with one for each $name."""
        return self.cursor().execute(sql, parameters)

    sql = execute

    def executemany(self, sql, rows):
        """Runs a statement once for each list or dict of parameters, all in one transaction."""
        return self.cursor().executemany(sql, rows)

    def register(self, name, table):
        """Makes a DataFrame a table that every query can read, or an Arrow table, or a dict with a list for each column.
        It is not copied, so do not change it as long as it is one. Another one with this name is replaced."""
        db = self._open()
        s = _stream(table)
        if C.bduck_register(db, name.encode(), ctypes.byref(s)):
            raise _error(C.bduck_error(db))
        return self

    def unregister(self, name):
        """Takes a table back that register() has made."""
        db = self._open()
        if C.bduck_unregister(db, name.encode()):
            raise _error(C.bduck_error(db))
        return self

    def begin(self):
        self.execute("begin")
        return self

    def commit(self):
        """Keeps what was done since begin(). Without it, every statement is kept on its own."""
        self._end("commit")

    def rollback(self):
        """Takes back what was done since begin()."""
        self._end("rollback")

    def _end(self, how):
        try:
            self.execute(how)
        except ProgrammingError as e:
            # PEP 249 lets programs call these at any time.
            if "no transaction is active" not in str(e):
                raise
        except DatabaseError as e:
            if "no transaction is active" not in str(e):
                raise

    def transaction(self):
        """`with con.transaction():` keeps all that is done inside of it, or nothing if there is an error."""
        return _Transaction(self)

    def interrupt(self):
        """Stops the statement that is running. Call it from another thread."""
        C.bduck_interrupt(self._open())

    def close(self):
        """Closes the file. A transaction that is still open is rolled back."""
        db, self._db = self._db, None
        # The thread behind it did not come along if this process was forked.
        if db is not None and self._pid == os.getpid():
            C.bduck_close(db)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def __del__(self):
        if getattr(self, "_db", None) is not None and os is not None:
            self.close()


class _Transaction:
    def __init__(self, con):
        self.con = con

    def __enter__(self):
        return self.con.begin()

    def __exit__(self, kind, *_):
        if kind is None:
            self.con.execute("commit")
        else:
            self.con.rollback()


for _e in (Warning, Error, InterfaceError, DatabaseError, DataError, OperationalError, IntegrityError, InternalError, ProgrammingError, NotSupportedError):
    setattr(Connection, _e.__name__, _e)


# ---- Queries


def _stream(table):
    try:
        return _tables.stream(table)
    except _values.Unfit as e:
        raise DataError(str(e)) from None


def _variable(name):
    """The variable with this name where this package was called from, if it is a table."""
    f = sys._getframe(1)
    while f and f.f_globals.get("__name__") == __name__:
        f = f.f_back
    if not f:
        return None
    # Until Python 3.12, f_locals of a function is a copy that keeps all its variables alive, so look only if there is such a one.
    code = f.f_code
    own = not code.co_flags & inspect.CO_OPTIMIZED or name in code.co_varnames + code.co_cellvars + code.co_freevars
    for names in (f.f_locals, f.f_globals) if own else (f.f_globals,):
        if _tables.is_table(names.get(name)):
            return names[name]


class Cursor:
    """A query and its result. The rows are worked out while they are read, so a result can be larger than memory."""

    arraysize = 1

    def __init__(self, connection):
        self.connection = connection
        self._q = None
        self._sql = None
        self._reset()

    def _reset(self):
        self._rows = iter(())
        self._schema = None
        self._begun = False
        self._over = False

    def _call(self, f, *args):
        """Calls something that can take long. The query may be stopped with Ctrl-C."""
        got = _watch.call(self.connection._open(), f, *args)
        if got < 0:
            raise _error(C.bduck_query_error(self._q))
        return got

    def _prepare(self, sql):
        db = self.connection._open()
        if not isinstance(sql, str):
            raise InterfaceError(f"SQL is text, not a value of the type {type(sql).__name__}")
        if self._q is not None and sql == self._sql:
            return
        self._finish()
        if "\0" in sql:
            raise ProgrammingError("Parser Error: there is a zero character in the SQL")
        q = ctypes.c_void_p()
        raw = sql.encode()
        if _watch.call(db, C.bduck_prepare, db, raw, ctypes.byref(q)):
            e = _error(C.bduck_query_error(q))
            C.bduck_finish(q)
            raise e
        self._q, self._sql = q, sql
        self._missing = list(iter(lambda n=itertools.count(): C.bduck_missing(q, next(n)), None))
        self._names = [C.bduck_parameter_name(q, i) for i in range(C.bduck_parameters(q))]

    def _bind(self, parameters):
        names = self._names
        if parameters is None:
            parameters = ()
        if isinstance(parameters, dict):
            given = {str(k).encode(): v for k, v in parameters.items()}
        elif isinstance(parameters, (str, bytes)) or not hasattr(parameters, "__iter__"):
            raise InterfaceError("parameters come in a list or a dict, also if there is only one")
        else:
            given = {str(i + 1).encode(): v for i, v in enumerate(parameters)}
        missing = [n.decode() for n in names if n not in given]
        extra = [n.decode() for n in given if n not in names]
        if missing or extra:
            what = f"there is no value for {', '.join(missing)}" if missing else f"the query does not have {', '.join(extra)}"
            raise ProgrammingError(f"the query has {len(names)} parameters and got {len(given)} values: {what}")
        for n in names:
            try:
                bad = _values.bind(self._q, n, given[n])
            except _values.Unfit as e:
                raise DataError(f"parameter {n.decode()}: {e}") from None
            if bad:
                raise _error(C.bduck_query_error(self._q))

    def execute(self, sql, parameters=None):
        """Runs one or more statements. The rows of the last one can be read from this cursor, which is also returned."""
        self._prepare(sql)
        self._reset()
        self._bind(parameters)
        for name in self._missing:
            table = _variable(name.decode())
            if table is not None and C.bduck_bind_table(self._q, name, ctypes.byref(_stream(table))):
                raise _error(C.bduck_query_error(self._q))
        self._call(C.bduck_start, self._q)
        self._begun = True
        return self

    def executemany(self, sql, rows):
        """Runs a statement once for each list or dict of parameters, all in one transaction."""
        own = True
        try:
            self.connection.execute("begin")
        except DatabaseError as e:
            if "within a transaction" not in str(e):
                raise
            own = False
        n = 0
        try:
            for row in rows:
                n += max(0, self.execute(sql, row).rowcount)
        except BaseException:
            if own:
                self.connection.rollback()
            raise
        if own:
            self.connection.execute("commit")
        self._reset()
        self._many = n
        return self

    # ---- What the result looks like

    @property
    def _shape(self):
        if self._schema is None:
            if not self._begun:
                return None
            s = ArrowSchema()
            if C.bduck_schema(self._q, ctypes.byref(s)):
                raise MemoryError()
            weakref.finalize(s, _release_schema, ctypes.addressof(s), s.release)
            self._schema = s
        return self._schema

    @property
    def columns(self):
        """The names of the columns."""
        return [C.bduck_column_name(self._q, i).decode() for i in range(C.bduck_columns(self._q))] if self._begun else []

    @property
    def types(self):
        """Their types, as SQL writes them."""
        return [C.bduck_column_type(self._q, i).decode() for i in range(C.bduck_columns(self._q))] if self._begun else []

    @property
    def description(self):
        """A tuple for each column, of which the first two parts are its name and its type. None if there is no result."""
        return [(n, t, None, None, None, None, None) for n, t in zip(self.columns, self.types)] or None

    @property
    def rowcount(self):
        """How many rows an INSERT, UPDATE, DELETE or COPY changed. -1 after other statements."""
        if not self._begun:
            return getattr(self, "_many", -1)
        return C.bduck_changed(self._q)

    # ---- Rows

    def _load(self):
        """Gets the next rows ready. False if there are no more."""
        if self._over or not self._begun:
            return False
        s = self._shape
        a = ArrowArray()
        if not self._call(C.bduck_batch, self._q, ctypes.byref(a)):
            self._over = True
            return False
        try:
            self._rows = zip(*[_values.column(a.children[i].contents, s.children[i].contents) for i in range(s.n_children)])
        finally:
            a.release(ctypes.byref(a))
        return True

    def _batches(self):
        """The rows that are left, as Arrow arrays, which are only there until the next one."""
        while not self._over:
            a = ArrowArray()
            if not self._call(C.bduck_batch, self._q, ctypes.byref(a)):
                self._over = True
                return
            try:
                yield a
            finally:
                a.release(ctypes.byref(a))

    def __iter__(self):
        return self

    def __next__(self):
        while True:
            for row in self._rows:
                return row
            if not self._load():
                raise StopIteration

    def fetchone(self):
        """The next row as a tuple, or None after the last."""
        self._need()
        return next(self, None)

    def fetchmany(self, size=None):
        """A list with the next rows, at most `size`."""
        self._need()
        return list(itertools.islice(self, self.arraysize if size is None else size))

    def fetchall(self):
        """A list with all rows that are left."""
        self._need()
        out = list(self._rows)
        while self._load():
            out.extend(self._rows)
        return out

    def _need(self):
        if not self._begun:
            raise InterfaceError("there is no result, as nothing was run")

    # ---- Whole tables

    def df(self):
        """The rows that are left as a pandas DataFrame. Needs pandas."""
        self._need()
        from ._pandas import frame
        return frame(self)

    def arrow(self):
        """The rows that are left as a pyarrow Table. Needs pyarrow."""
        import pyarrow
        return pyarrow.table(self)

    def pl(self):
        """The rows that are left as a polars DataFrame. Needs polars."""
        import polars
        return polars.DataFrame(self)

    def __arrow_c_schema__(self):
        self._need()
        s = ArrowSchema()
        if C.bduck_schema(self._q, ctypes.byref(s)):
            raise MemoryError()
        return capsule(s)

    def __arrow_c_stream__(self, requested_schema=None):
        """Hands the rows that are left to any package that knows Arrow, such as pyarrow, polars or pandas."""
        self._need()
        s = ArrowArrayStream()
        if C.bduck_stream(self._q, ctypes.byref(s)):
            raise _error(C.bduck_query_error(self._q))
        # The stream has the query now, and the next one of this cursor must not disturb it.
        C.bduck_finish(self._q)
        self._q, self._sql, self._over, self._begun = None, None, True, False
        self._rows = iter(())
        return capsule(s)

    # ---- The end

    def _finish(self):
        q, self._q, self._sql = self._q, None, None
        if q is not None and self.connection._pid == os.getpid():
            C.bduck_finish(q)

    def close(self):
        self._reset()
        self._finish()

    def setinputsizes(self, sizes):
        pass

    def setoutputsize(self, size, column=None):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def __del__(self):
        if getattr(self, "_q", None) is not None and os is not None:
            self._finish()


def _release_schema(at, release):
    release(ctypes.cast(at, ctypes.POINTER(ArrowSchema)))
