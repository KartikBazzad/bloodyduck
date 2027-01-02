# Extensions

*Comes with the next release. 0.7 does not have it yet.*

An extension adds functions and file formats to BloodyDuck. It is a program of its own, in any language, and
`LOAD` starts it. From then on its functions are used like all others.

For a short formula you need no extension: [`CREATE FUNCTION`](SQL.md#functions-of-your-own) makes a function out of SQL,
which is faster and stays in the database file.

- [In Python](#in-python) · [In C](#in-c)
- [Loading](#loading) · [What to know](#what-to-know)
- [The protocol](#the-protocol), for other languages

## In Python

Get [`bloodyduck_extension.py`](../extensions/bloodyduck_extension.py) and put your extension next to it. That is all it needs, besides
Python 3.9 or newer. The [Python package](PYTHON.md) has that file in it.

```python
# birdcalls.py
from bloodyduck_extension import Extension

ext = Extension("birdcalls", "1.0", "What birds say")

@ext.function
def call(species: str, times: int = 1) -> str:
    "What a bird says"
    return " ".join([{"teal": "krick", "mallard": "quack"}.get(species, "?")] * times)

ext.run()
```

```sql
load 'birdcalls.py';
select species, call(species, 2) as says from (values ('mallard'), ('teal'), (null)) t(species);
select call('mallard', times := 3) as loud;
```

```text
┌─────────┬─────────────┐
│ species │ says        │
│ varchar │ varchar     │
├─────────┼─────────────┤
│ mallard │ quack quack │
│ teal    │ krick krick │
│ NULL    │ NULL        │
└─────────┴─────────────┘
3 rows
┌───────────────────┐
│ loud              │
│ varchar           │
├───────────────────┤
│ quack quack quack │
└───────────────────┘
1 row
```

The annotations say which types a function takes and returns. These can be `int`, `float`, `str`, `bool`, `bytes`, `date`, `time`, `datetime` and
`timedelta`, or any type of SQL as text, such as `"DECIMAL(12,2)"`, `"BIGINT[]"` or `"STRUCT(x DOUBLE, y DOUBLE)"`. A parameter without one takes
everything. Lists, structs and maps are lists and dicts, a `DECIMAL` is a `Decimal`, and an `INTERVAL` is text such as `3 days`. A default makes a parameter optional, and `*names` takes any number of values.

An error in the function ends the statement with its message.

| `@ext.function(...)` | |
|---|---|
| `batch=True` | The function gets a list for each parameter, with up to some thousand rows, and returns a list. This is the way to use numpy, or to ask a service for many things at once |
| `volatile=True` | The result can be another one each time, as with `random()`. Otherwise equal calls in a query are made once |
| `nulls=True` | The function wants to see `None`. Otherwise the result is NULL when an argument is, and nobody asks |
| `name="..."`, `returns="..."` | Instead of what the definition says |

### Tables and file formats

A function for `FROM` returns its columns and its rows. With `endings`, files with such a name are read by it:

```python
# notes.py
from bloodyduck_extension import Extension

ext = Extension("notes", "1.0", "Reads field notes")

@ext.table(endings=[".notes"])
def read_notes(path: str, birder: str = None):
    "One sighting in each line: the day, who, and which bird"
    def rows():
        with open(path) as file:
            for line in file:
                day, who, species = line.rstrip("\n").split(" ", 2)
                if birder in (None, who): yield day, who, species
    return {"day": "VARCHAR", "birder": "VARCHAR", "species": "VARCHAR"}, rows()

ext.run()
```

```bash
printf '2026-05-01 ada teal\n2026-05-01 ben green-winged teal\n2026-05-02 ada smew\n' > may.notes
```

```sql
load 'notes.py';
select day::date as day, species from 'may.notes' where birder = 'ada';
select count(*) as n from read_notes('may.notes', birder := 'ben');
```

```text
┌────────────┬─────────┐
│ day        │ species │
│ date       │ varchar │
├────────────┼─────────┤
│ 2026-05-01 │ teal    │
│ 2026-05-02 │ smew    │
└────────────┴─────────┘
2 rows
┌────────┐
│ n      │
│ bigint │
├────────┤
│      1 │
└────────┘
1 row
```

The rows can be a list, a generator, or anything else to go through. They are fetched while the program makes them, so they do not have to fit in its memory, and with a `LIMIT` it
may never be asked for the rest. Two more things make a query faster:

- **Return a function instead of the rows.** It gets the names of the columns that the query needs, and returns rows with only those.
- **Return a third value,** about how many rows there are. It helps to choose the order of joins.

[`weblog.py`](../extensions/examples/weblog.py) is a complete example, which reads the logs of web servers.

## In C

C needs [`bloodyduck_extension.h`](../extensions/bloodyduck_extension.h), which is also in the download of the [library](C.md#get-it), and nothing to link. It works in C++ too.

```c
// flight.c
#include <math.h>
#include "bloodyduck_extension.h"

// How far a bird gets, and how much of its weight is left.
static void range_km(bdx_call *c) {
    for (uint64_t i = 0; i < bdx_rows(c); i++) {
        double hours = bdx_double(c, 0, i), speed = bdx_double(c, 1, i);
        if (hours < 0) { bdx_fail(c, "range_km(): %g hours are too few", hours); return; }
        bdx_put_double(c, 0, hours * speed);
    }
}

int main(void) {
    bdx_extension *x = bdx_new("flight", "1.0", "How birds fly");
    bdx_function *f = bdx_add(x, "range_km", "DOUBLE", range_km, "How far a bird gets");
    bdx_param(f, "hours", "DOUBLE", NULL);
    bdx_param(f, "speed", "DOUBLE", "60");
    return bdx_run(x);
}
```

```bash
cc -O2 -o flight flight.c
```

```sql
load './flight';
select range_km(12) as km, range_km(2, speed := 45.5) as slow;
```

```text
┌────────┬────────┐
│ km     │ slow   │
│ double │ double │
├────────┼────────┤
│  720.0 │   91.0 │
└────────┴────────┘
1 row
```

A function goes through its rows, reads arguments with `bdx_int()`, `bdx_double()`, `bdx_bool()` and `bdx_text()`, and puts one value for each row, in their order. The comments in the header describe the rest,
and [`geo.c`](../extensions/examples/geo.c) also has a function for `FROM`.

## Loading

| | |
|---|---|
| `LOAD 'folder/geo'`, `LOAD 'geo.py'` | Starts that program. Without a folder it is looked for in the current one |
| `LOAD geo` | Starts `bloodyduck-geo`, wherever it is in the `PATH` |
| `bloodyduck -load X ...` | Does the same before anything else. It can be there several times |
| `bloodyduck serve -load X birds.bdb` | For all clients of a [server](SERVER.md), who cannot use `LOAD` themselves |
| `SELECT * FROM duckdb_extensions()` | What is loaded |
| `SELECT * FROM duckdb_functions()` | Its functions, among the others |

In Python it is `con.execute("load 'geo.py'")`, and in C `bduck_exec(db, "load 'geo.py'")`.

- **Loading lasts until the database is closed,** and is not saved in it. A view, a default or a function that uses an extension fails while that is not loaded.
- **Loading again** takes the new version of the program.
- **Extensions of DuckDB** do not work here. What `httpfs`, `parquet`, `json`, `icu`, `aws` and `autocomplete` do is built in, and `INSTALL` and `LOAD` with these names do nothing.
- **The program needs the right to run** (`chmod +x`). A `.py` file without it is given to `python3`.
- **Names:** an extension cannot replace a function that is there. One made with `CREATE FUNCTION` goes before one of an extension.

## What to know

- **An extension can do whatever you can.** It is a program that runs with your rights, so only load what you trust. If it reads files, clients of a server
  can read them through it, also without `-files`.
- **A mistake in it does not harm the database.** If the program ends, hangs or answers nonsense, the statement fails or can be stopped with Ctrl-C, and the next one starts it afresh.
- **Speed:** a million calls take about 0.1 seconds in Python and 0.02 in C, as many rows travel at once. Several cores mean several copies of the program,
  so it should not count on seeing all rows, or in any order. It stays between statements, so it can load something large at the start and keep it.
- **Only what is needed is asked.** A function in a `CASE` or behind another condition in `WHERE` sees the rows that get there. In `AND`, those with an extension come last.
- **`print()` in Python** and `printf()` in C go to the error output, as the standard output belongs to the messages.
- **The rows of a function in `FROM`** are kept until the query ends. What does not fit in memory goes to the temporary file. Its arguments must be constants.
- **Not possible:** aggregates and window functions, writing file formats, calls in a lambda, and in the `ON` of an outer join one that reads both sides.
- **In a web page** there are no extensions, since no program can be started there.

## The protocol

BloodyDuck writes messages to the standard input of the program and reads one answer for each from its standard output. It never sends a
second one before the first is answered. When the input ends, the program should too. What it writes to its error output is shown to the user.

All numbers are little-endian, and everything starts at a multiple of 8 bytes, with zeros in between. Below, `u64` is a number, and `text` is
its length in bytes as a `u64`, then UTF-8, then zeros up to the next multiple of 8. A list is its length as a `u64`, then that many of what is behind it.

Each message starts with 16 bytes: `BDUX`, the kind as a `u32`, and the length of what follows as a `u64`.

| Kind | To the program | Answer |
|---|---|---|
| 1, hello | `u64` version of the protocol, which is 1; `text` name of the engine | 101 |
| 2, call | `text` function; `u64` rows; list of columns | 102: `u64` rows, one column |
| 3, open | `text` function; list of columns with one row, its arguments | 103: list of `text` name and `text` type; `u64` about how many rows, or 0 |
| 4, read | `u64` most rows; list of `u64`, the numbers of the wanted columns from 0 | 104: `u64` rows, then the wanted columns if there are any. No rows mean the end |
| 5, close | Nothing. Only comes before the end was reached | 105: nothing |

Instead of these, any answer can be **199**: `text`, the message of an error. The program goes on, but what was open is closed.

**The answer to hello** is `u64` version of the protocol; `text` name; `text` version; `text` description; and a list of functions, each of them:

- `text` name; `text` description;
- `u64` flags, added up: 1 it is for `FROM`, 2 the result can be different each time, 4 it wants to see NULL, 8 the last parameter can be there any number of times;
- `text` type of the result, empty for `FROM`;
- list of parameters: `text` name; `text` type or `ANY`; `u64` 1 if there is a default, and only then `text` default, as in SQL;
- list of `text`, the endings of files that it reads. The path is its first argument.

**A column** is `text` type; `u64` kind; `u64` 1 if there are NULLs, and only then a byte for each row, 0 for NULL, filled up with zeros; then the values:

| Kind | Types | Values |
|---|---|---|
| 1 | `BOOLEAN` | A byte for each row, 0 or 1, filled up |
| 2 | `BIGINT` and all other whole numbers; `DATE` in days since 1970; `TIME`, `TIMESTAMP` and `TIMESTAMPTZ` in microseconds | An `i64` for each row |
| 3 | `DOUBLE`, `REAL` | An `f64` for each row |
| 4 | `VARCHAR`; `DECIMAL` and `INTERVAL` as text; `JSON`, lists, structs and maps as JSON | A `u64` for each row and one more: where the text of the row starts, and at last where all ends. Then all texts, filled up |
| 5 | `BLOB` | The same with bytes |

The type is there for programs that take `ANY`. In answers it is not looked at, but the kind must fit the type that was promised.

This is version 1, and it can still change until BloodyDuck 1.0.
