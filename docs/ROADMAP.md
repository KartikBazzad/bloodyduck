# Roadmap

What comes next, in order, and why. What works today is in the [SQL reference](SQL.md).

BloodyDuck answers all 22 TPC-H queries at about DuckDB's speed, there are programs to download for macOS and
Linux, and most of the SQL people type every day works. Files larger than memory can be imported, changed and
exported. Regular expressions work too, and so do lists, structs and JSON, also in files. Programs in
[Python](PYTHON.md) and [C](C.md) can use all of it.

| | Step | Size | What you can do after it |
|---|---|---|---|
| 1 | [DataFrames as tables](#1-dataframes-as-tables) | Small | Query a pandas or Arrow table from Python without a file in between |
| 2 | [DECIMAL with 38 digits](#2-decimal-with-38-digits) | Medium | Exact sums and products of large numbers |
| 3 | [Faster grouping](#3-faster-grouping) | Medium | TPC-H's Q1 and Q18 as fast as in DuckDB |

Medium is about as much as transactions or reading many files.

## 1. DataFrames as tables

Results go out to pandas, pyarrow and polars, but tables only come in through a file or row by row. All three hand out Arrow
arrays, which is also how the library gives its results, so one scan over Arrow arrays covers them all, and C programs too.

**Done when** `con.register("birds", df)` makes a DataFrame of ten million rows a table, without copying its numbers.

## 2. DECIMAL with 38 digits

Sums already have 38 digits inside, but a result with more than 18 is refused. This is the difference to DuckDB that random tests
find most often. Lists, structs and Arrow already have room for it.

**Done when** the random tests against DuckDB need no exception for long DECIMAL values.

## 3. Faster grouping

On average a TPC-H query takes 1.05 times as long as in DuckDB. Q18 (1.8 times) and Q1 (1.4 times) are the worst, and both
are about grouping.

**Done when** neither takes more than 1.1 times as long.

## Along the way

- **Smaller gaps in the SQL.** They can be closed one at a time: maps, `json_each()`, `list_zip()`, `format()`, `uuid()`, samples, `CHECK`, macros, sequences,
  schemas and `ATTACH`.
- **Safari, Firefox and a phone** for the web page. So far it has been tested in Chrome.
- **Speed.** Reading Parquet takes 1.2 times as long as in DuckDB and writing it 1.3 times. A query for one
  field of a struct in a Parquet file still reads all of its fields. Joins on `IS NOT DISTINCT FROM` compare every pair.
- **The Python package on PyPI,** so that `pip install bloodyduck` is enough.
- **Time zones, TIME and INTERVAL values**, when somebody needs them.
- **The shell:** searching the history with Ctrl-R, and tables that line up with wide characters.

## Not planned

- **Several programs writing one file at once**, or a server. It is a database inside one program.
- **Indexes and primary keys.** Statistics already skip most of the data in analytical queries.
- **Extensions**, and reading from S3 or the web.
