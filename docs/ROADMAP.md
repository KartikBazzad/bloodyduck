# Roadmap

What comes next, in order, and why. What works today is in the [SQL reference](SQL.md).

BloodyDuck answers all 22 TPC-H queries at about DuckDB's speed, there are programs to download for macOS and
Linux, and most of the SQL people type every day works. Files larger than memory can be imported, changed and
exported. Regular expressions work too, and so do lists, structs and JSON, also in files, and DECIMAL has all
its 38 digits. Programs in [Python](PYTHON.md) and [C](C.md) can use all of it, and query their own DataFrames and
Arrow tables.

| | Step | Size | What you can do after it |
|---|---|---|---|
| 1 | [Faster grouping](#1-faster-grouping) | Medium | TPC-H's Q1 and Q18 as fast as in DuckDB |
| 2 | [The missing types](#2-the-missing-types) | Medium | Read every DataFrame and Parquet file, whatever is in it |

Medium is about as much as transactions or reading many files.

## 1. Faster grouping

On average a TPC-H query takes 1.05 times as long as in DuckDB. Q18 (1.8 times) and Q1 (1.4 times) are the worst, and both
are about grouping. So is the largest gap for long DECIMALs: five million rows with a million different ones take 3.6 times as long.

**Done when** neither takes more than 1.1 times as long.

## 2. The missing types

A DataFrame or a Parquet file with binary data, times without a date or intervals is refused today, and a map or a time zone
becomes something simpler. These are the types `BLOB`, `TIME`, `INTERVAL`, `MAP` and `TIMESTAMP WITH TIME ZONE`.

**Done when** each of them comes out of a Parquet file and a DataFrame as it went in.

## Along the way

- **Smaller gaps in the SQL.** They can be closed one at a time: `json_each()`, `list_zip()`, `format()`, `uuid()`, samples, `CHECK`, macros, sequences,
  schemas and `ATTACH`.
- **Safari, Firefox and a phone** for the web page. So far it has been tested in Chrome.
- **Speed.** Reading Parquet takes 1.2 times as long as in DuckDB and writing it 1.3 times. A query for one
  field of a struct in a Parquet file still reads all of its fields. Joins on `IS NOT DISTINCT FROM` compare every pair.
- **The Python package on PyPI,** so that `pip install bloodyduck` is enough.
- **The shell:** searching the history with Ctrl-R, and tables that line up with wide characters.

## Not planned

- **Several programs writing one file at once**, or a server. It is a database inside one program.
- **Indexes and primary keys.** Statistics already skip most of the data in analytical queries.
- **Extensions**, and reading from S3 or the web.
