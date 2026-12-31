# BloodyDuck in Python

The Python package runs the whole database inside your program. There is no server, and it needs nothing but Python
3.9 or newer, on macOS 15 or newer with Apple silicon or on Linux. pandas, pyarrow and polars are only needed for tables of their
own kind.

- [Install it](#install-it)
- [First steps](#first-steps)
- [Values from your program](#values-from-your-program)
- [Results](#results)
- [DataFrames as tables](#dataframes-as-tables)
- [Many rows into a table](#many-rows-into-a-table)
- [Transactions](#transactions)
- [Errors, and stopping a query](#errors-and-stopping-a-query)
- [Threads and other programs](#threads-and-other-programs)
- [What is missing](#what-is-missing)

## Install it

The package is not on PyPI yet. Each [release](https://github.com/KartikBazzad/bloodyduck/releases)
has a file for each system that ends in `.whl`. Download yours and give it to `pip`:

```text
pip install bloodyduck-0.7.0-py3-none-macosx_15_0_arm64.whl
```

For the newest source, build it as the [README](../README.md#work-on-it) shows.

## First steps

```python
import bloodyduck

con = bloodyduck.connect("birds.bdb")
con.execute("create table sightings (species varchar, n int, day date)")
con.execute("insert into sightings values ('teal', 4, '2026-01-02'), ('smew', 1, '2026-01-02'), ('teal', 2, '2026-01-05')")

for species, total in con.execute("select species, sum(n) from sightings group by all order by species"):
    print(species, total)
```
```text
smew 1
teal 6
```

- `connect()` without a name gives a database in memory, and `connect(name, read_only=True)` never writes to the file.
- Everything in the [SQL reference](SQL.md) works, so `con.execute("from 'data/*.parquet'")` reads files with nothing to import. So do files [from the web and from S3](SQL.md#files-from-the-web-and-from-s3).
- A statement is saved as soon as it is done, unless you [begin a transaction](#transactions).
- `with bloodyduck.connect(name) as con:` closes the file at the end, and so does `con.close()`.

## Values from your program

Leave the places open in the SQL and hand the values over next to it. They are never read as SQL, so nobody can
sneak any in.

```python
import datetime

rows = con.execute("select species, n from sightings where day >= ? and n > ?", [datetime.date(2026, 1, 1), 1])
print(rows.fetchall())

rows = con.execute("select count(*) from sightings where species in (from unnest($names))", {"names": ["teal", "gadwall"]})
print(rows.fetchone())
```
```text
[('teal', 4), ('teal', 2)]
(2,)
```

`?` and `$1` take a list, and `$name` takes a dict. These types can go in and come out:

| SQL | Python | In a DataFrame |
|---|---|---|
| `BOOLEAN` | `bool` | `bool`, or `object` if there are NULLs |
| `BIGINT` | `int` | `int64`, or `float64` if there are NULLs |
| `DOUBLE` | `float` | `float64` |
| `DECIMAL` | `decimal.Decimal`, exact | `float64` |
| `VARCHAR` | `str` | text |
| `BLOB` | `bytes` | `object` |
| `DATE`, `TIMESTAMP` | `datetime.date`, `datetime.datetime` | `datetime64[us]` |
| `TIMESTAMPTZ` | `datetime.datetime` with a time zone | `datetime64[us, zone]` |
| `TIME` | `datetime.time` | `object` |
| `INTERVAL` | `datetime.timedelta`, where a month is 30 days | `timedelta64[us]` |
| Lists, structs | `list`, `dict` | `object` |
| Maps | `dict`, or a list of pairs if the keys are lists, structs or maps | `object` |
| `JSON` | `str`, for `json.loads()` | text |
| `NULL` | `None` | `NaN`, `NaT` or `None` |

A `dict` whose keys are all text goes in as a struct, and any other as a map. `arrow()` keeps the months of an interval apart. A number of numpy goes in like one of Python, and `NaT` and `NA` of
pandas go in as `NULL`.

## Results

The rows are worked out while you read them, so a loop over a result larger than memory is fine.

```python
result = con.execute("from sightings order by day, species")
print(result.columns, result.types)
print(result.fetchone())
print(result.fetchmany(10))
```
```text
['species', 'n', 'day'] ['VARCHAR', 'BIGINT', 'DATE']
('smew', 1, datetime.date(2026, 1, 2))
[('teal', 4, datetime.date(2026, 1, 2)), ('teal', 2, datetime.date(2026, 1, 5))]
```

For whole tables there is `df()` for pandas, `arrow()` for pyarrow, and `pl()` for polars:

```python
df = con.execute("select species, sum(n) as birds, max(day) as last from sightings group by all order by birds desc").df()
print(df)
```
```text
  species  birds       last
0    teal      6 2026-01-05
1    smew      1 2026-01-02
```

`arrow()` keeps every type exactly, also DECIMAL, intervals, lists, structs and maps. Any other package that knows Arrow can take a result as it is, as in
`pyarrow.RecordBatchReader.from_stream(result)`, which reads it piece by piece.

`con.execute()` makes a cursor for each query. To use one again, make it with `con.cursor()`. It has the result of the last query it ran.

## DataFrames as tables

A query can read a DataFrame of your program by the name of its variable:

```python
import pandas as pd

places = pd.DataFrame({"species": ["teal", "smew"], "lake": ["north", "south"]})
print(con.execute("select lake, sum(n) from sightings join places using (species) group by all order by lake").fetchall())
```
```text
[('north', 6), ('south', 1)]
```

This finds DataFrames of pandas and polars, tables of pyarrow, and everything else that hands out Arrow data, also the result of
another query. It looks where `execute()` was called: first at the local variables, then at the global ones. A table or view of the database with
that name comes first.

`register()` gives a table a name that all queries of the connection know, until `unregister()`. It also takes a dict with
a list or a numpy array for each column, which needs no other package:

```python
con.register("weights", {"species": ["teal", "smew"], "grams": [330, 610]})
print(con.execute("select species, grams from weights where grams > 500").fetchall())
con.unregister("weights")
```
```text
[('smew', 610)]
```

- **Numbers and dates are not copied**, so a DataFrame of ten million rows is a table within a tenth of a second. Do not change its values while it is
  registered.
- **SQL cannot change it.** `create table birds as from df` makes a table that it can, and that is saved.
- **The index of a pandas DataFrame** is not part of the table. `df.reset_index()` makes it a column.
- **NaN in a pandas DataFrame** is `NULL`, as pandas means it. In an Arrow or polars table NaN stays NaN.
- **Whole numbers** of all sizes become `BIGINT`, or `DECIMAL` where a Python number is too large for that, and categories become `VARCHAR`. Timestamps with a time zone stay the same moments, and SQL shows them in the time zone of the connection.
- **Refused, with the name of the column:** columns with values of different kinds, numbers with more than 38 digits, and
  timestamps, times and intervals finer than a microsecond, which `df.t.astype("datetime64[us]")` cuts off.
- **A `RecordBatchReader` can only be read once.** `register()` takes all of it out, so then many queries can read it.

## Many rows into a table

`executemany()` runs a statement for each row, all in one transaction. That is good for thousands of rows:

```python
rows = [("pintail", i, datetime.date(2026, 2, 1)) for i in range(1000)]
print(con.executemany("insert into sightings values (?, ?, ?)", rows).rowcount)
```
```text
1000
```

For millions, put them into a DataFrame, an Arrow table or a dict of columns, and make a table from that. All cores work on it:

```python
con.execute("create table totals as from df")
print(con.execute("select * from totals").fetchall())
```
```text
[('teal', 6, datetime.datetime(2026, 1, 5, 0, 0)), ('smew', 1, datetime.datetime(2026, 1, 2, 0, 0))]
```

## Transactions

```python
with con.transaction():
    con.execute("delete from sightings where species = 'pintail'")
    con.execute("insert into sightings values ('pintail', 499500, '2026-02-01')")
```

This keeps both or, if something goes wrong inside of it, neither. `con.begin()`, `con.commit()` and `con.rollback()` do the
same by hand.

## Errors, and stopping a query

```python
try:
    con.execute("select wingspan from sightings")
except bloodyduck.Error as e:
    print(type(e).__name__)
    print(e)
```
```text
ProgrammingError
Binder Error: column "wingspan" not found
```

Every error is a `bloodyduck.Error`, and more exactly one of the kinds of [PEP 249](https://peps.python.org/pep-0249/), such as `ProgrammingError`,
`DataError`, `IntegrityError` for a key that is there already, or `OperationalError`. An error can also come while you read, since that is when the work is done.

Ctrl-C stops a query, and the database is as good as before. From another thread, `con.interrupt()` does the same.

## Threads and other programs

- **Threads** can share a connection. It runs one statement at a time, on all cores, and the others wait.
- **Several results at once** are fine. When another query comes before a result is read to its end, the rest is kept
  in memory. If that would be more than 1 GB, reading on fails with an `OperationalError`.
- **Several programs** can open the same file, and so can several connections of one program. Each statement sees what was saved before it. Those that write take turns, and after
  10 seconds of waiting there is an `OperationalError`. `set lock_timeout = '1 minute'` changes that.
- **A transaction that has read something** and then wants to write fails with an `OperationalError`, if another program has saved something in between. Run
  it again, from its first query. One that starts with a change only has to wait for its turn.
- **After `os.fork()`** the child has to open the database again. `multiprocessing` with `spawn` does so anyway.

## What is missing

- **Types:** what the [SQL reference](SQL.md#not-supported) lists. Python has no dates
  before the year 1 or after 9999, so cast those to VARCHAR in the query.
- **Your own functions** from the same program, called from SQL. An [extension](EXTENSIONS.md#in-python) does it with a program of its own: `con.execute("load 'geo.py'")`.
- **Windows, and Macs with Intel processors.**
