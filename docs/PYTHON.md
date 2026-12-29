# BloodyDuck in Python

The Python package runs the whole database inside your program. There is no server, and it needs nothing but Python
3.9 or newer, on macOS 15 or newer with Apple silicon or on Linux. pandas, pyarrow and polars are only needed for results of their
own kind.

- [Install it](#install-it)
- [First steps](#first-steps)
- [Values from your program](#values-from-your-program)
- [Results](#results)
- [Many rows into a table](#many-rows-into-a-table)
- [Transactions](#transactions)
- [Errors, and stopping a query](#errors-and-stopping-a-query)
- [Threads and other programs](#threads-and-other-programs)
- [What is missing](#what-is-missing)

## Install it

The package is not on PyPI yet. From version 0.7 on, each [release](https://github.com/KartikBazzad/bloodyduck/releases)
has a file for each system that ends in `.whl`. Download yours and give it to `pip`:

```text
pip install bloodyduck-0.7.0-py3-none-macosx_15_0_arm64.whl
```

Until then, or for the newest source, build it as the [README](../README.md#work-on-it) shows.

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
- Everything in the [SQL reference](SQL.md) works, so `con.execute("from 'data/*.parquet'")` reads files with nothing to import.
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
| `DATE`, `TIMESTAMP` | `datetime.date`, `datetime.datetime` | `datetime64[us]` |
| Lists, structs | `list`, `dict` | `object` |
| `JSON` | `str`, for `json.loads()` | text |
| `NULL` | `None` | `NaN`, `NaT` or `None` |

A `datetime` with a time zone goes in as UTC. A number of numpy goes in like one of Python, and `NaT` and `NA` of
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

`arrow()` keeps every type exactly, also DECIMAL, lists and structs. Any other package that knows Arrow can take a result as it is, as in
`pyarrow.RecordBatchReader.from_stream(result)`, which reads it piece by piece.

`con.execute()` makes a cursor for each query. To use one again, make it with `con.cursor()`. It has the result of the last query it ran.

## Many rows into a table

`executemany()` runs a statement for each row, all in one transaction. That is good for thousands of rows:

```python
rows = [("pintail", i, datetime.date(2026, 2, 1)) for i in range(1000)]
print(con.executemany("insert into sightings values (?, ?, ?)", rows).rowcount)
```
```text
1000
```

For millions, write a file and import it. That takes no more than two lines, and all cores work on it:

```python
df.to_parquet("totals.parquet")
con.execute("create table totals as from 'totals.parquet'")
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
`DataError` or `OperationalError`. An error can also come while you read, since that is when the work is done.

Ctrl-C stops a query, and the database is as good as before. From another thread, `con.interrupt()` does the same.

## Threads and other programs

- **Threads** can share a connection. It runs one statement at a time, on all cores, and the others wait.
- **Several results at once** are fine. When another query comes before a result is read to its end, the rest is kept
  in memory. If that would be more than 1 GB, reading on fails with an `OperationalError`.
- **One file can be open for writing once**, in this program or any other, and any number of times with
  `read_only=True` when nobody writes. Share the connection inside of a program.
- **After `os.fork()`** the child has to open the database again. `multiprocessing` with `spawn` does so anyway.

## What is missing

- **DataFrames and Arrow tables inside of SQL.** Go through a Parquet file, as above. Results do go out as both.
- **Types:** what the [SQL reference](SQL.md#not-supported) lists. DECIMAL values can have 18 digits, and Python has no dates
  before the year 1 or after 9999, so cast those to VARCHAR in the query.
- **Your own functions** in Python, called from SQL.
- **Windows, and Macs with Intel processors.**
