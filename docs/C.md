# BloodyDuck as a C library

The library is one file, `libbloodyduck.dylib` or `libbloodyduck.so`, with one header, [`bloodyduck.h`](../lib/bloodyduck.h).
The header describes every function. Everything that can call C can use it, and the [Python package](PYTHON.md) does.

- [Get it](#get-it)
- [A program](#a-program)
- [How it behaves](#how-it-behaves)
- [Arrow](#arrow)
- [Your own tables](#your-own-tables)

## Get it

From version 0.7 on, each [release](https://github.com/KartikBazzad/bloodyduck/releases) has a `libbloodyduck-....tar.gz` for macOS 15 or newer on
Apple silicon, and for Linux with glibc 2.28 or newer, on x86-64 (with AVX2) and arm64. Until then, or for the newest source,
build it with `tools/build-lib.sh`, as the [README](../README.md#work-on-it) shows.

```text
cc birds.c -I libbloodyduck -L libbloodyduck -lbloodyduck -Wl,-rpath,libbloodyduck -o birds
```

## A program

```c
#include <bloodyduck.h>
#include <stdio.h>
#include <stdlib.h>

static void die(const char *why) {
    fprintf(stderr, "%s\n", why);
    exit(1);
}

int main(void) {
    bduck *db;
    if (bduck_open(NULL, 0, &db)) die(bduck_error(db)); // NULL is a database in memory
    if (bduck_exec(db, "create table birds (species varchar, n int, day date);"
                       "insert into birds values ('teal', 4, '2026-01-02'), ('smew', 1, '2026-01-02'), ('teal', 2, '2026-01-05')"))
        die(bduck_error(db));

    bduck_query *q;
    if (bduck_prepare(db, "select species, sum(n) from birds where day >= $since group by all order by species", &q))
        die(bduck_query_error(q));
    bduck_bind_as(q, "since", "DATE", "2026-01-02");

    int more;
    while ((more = bduck_next(q)) == 1) printf("%s %lld\n", bduck_text(q, 0, NULL), (long long)bduck_int64(q, 1));
    if (more < 0) die(bduck_query_error(q));

    bduck_finish(q);
    bduck_close(db);
}
```
```text
smew 1
teal 6
```

## How it behaves

- **Errors:** functions that return `int` give 0, or -1 when something went wrong. `bduck_error()` then has the reason for
  a database, and `bduck_query_error()` for a query. Both have to be closed or finished also after they failed.
- **Open values** are written `?`, `$1` or `$name`. `?` and `$1` go by their number, which is `"1"` for the first. Bind them
  with their C type, or with `bduck_bind_as()` for everything that SQL can cast from text.
- **Running again:** bind other values and call `bduck_next()` or `bduck_start()`.
- **Memory:** rows are worked out while you read, so a result can be larger than memory. When another query of the same database comes
  before all is read, the rest is kept, up to 1 GB. Beyond that this result fails.
- **Threads:** a database can be used from any thread. Its statements run one after the other, each on all cores.
  A query is for one thread at a time. `bduck_interrupt()` stops what is running, from any thread.
- **Files:** any number of programs can have the same file open. Those that write [take turns](PYTHON.md#threads-and-other-programs). With `BDUCK_READONLY` a program never writes.
- **After `fork()`** a child must not use a database that was open before.

The header can still change until version 1.0.

## Arrow

`bduck_next()` and `bduck_text()` are easy, but they go through one value at a time. For many rows, and for lists and
structs, take the result as [Arrow](https://arrow.apache.org/docs/format/CDataInterface.html) arrays with `bduck_batch()`, or all of it with `bduck_stream()`. The structs of Arrow's C interface are in the
header, so there is no other library to link.

| SQL | Arrow |
|---|---|
| `BOOLEAN` | bool |
| `BIGINT` | int64 |
| `DOUBLE` | float64 |
| `DECIMAL(w,s)` | decimal128(w, s) |
| `VARCHAR`, `JSON` | utf8 |
| `BLOB` | binary |
| `DATE` | date32 |
| `TIME` | time64 in microseconds |
| `TIMESTAMP` | timestamp in microseconds, without a time zone |
| `TIMESTAMPTZ` | timestamp in microseconds, with the time zone of the session |
| `INTERVAL` | interval of months, days and nanoseconds |
| Lists, structs, maps | list, struct, map |

## Your own tables

A query can read Arrow arrays of your program as a table. `bduck_register()` takes them as an `ArrowArrayStream` of structs, with a
field for each column:

```text
struct ArrowArrayStream rows = ...;
if (bduck_register(db, "birds", &rows)) die(bduck_error(db));
bduck_exec(db, "create table copy as from birds");
bduck_unregister(db, "birds");
```

- **Nothing is copied.** The arrays have to stay as they are until the library releases them, which it does on the thread that calls
  `bduck_unregister()`, `bduck_register()` with the same name, or `bduck_close()`.
- **The stream** is read to its end and released at once, also when something is wrong with it.
- **For one query only,** `bduck_missing()` says which tables a prepared query reads and the database does not have, and `bduck_bind_table()`
  fills them in. This is how the Python package finds variables.
- **Types:** all whole numbers, floating point numbers, booleans, text, binary data, dates, times, timestamps with and without a time zone, intervals,
  decimals of up to 38 digits, lists, structs, maps, and dictionaries of all but lists and structs.
