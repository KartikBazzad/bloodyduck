# Roadmap

What comes next, in order, and why. What works today is in the [SQL reference](SQL.md).

BloodyDuck answers most of the 22 TPC-H queries faster than DuckDB, there are programs to download for macOS and
Linux, and most of the SQL people type every day works. Files larger than memory can be imported, changed and
exported. Regular expressions work too, and so do lists, structs, maps and JSON, also in files, and DECIMAL has all
its 38 digits. Binary data, times, intervals and time zones come out of Parquet files and DataFrames as they went in. Grouping is about as fast as in DuckDB. Programs in [Python](PYTHON.md) and [C](C.md) can use all of it, and query their own DataFrames and
Arrow tables. Several programs can work on the same database file at the same time.

| | Step | Size | What you can do after it |
|---|---|---|---|
| 1 | [A server](#1-a-server) | Medium | Reach a database from other computers, and with the tools that know PostgreSQL |
| 2 | [Indexes and primary keys](#2-indexes-and-primary-keys) | Large | Find one row in millions at once, and have the database refuse duplicates |
| 3 | [Files from the web, and extensions](#3-files-from-the-web-and-extensions) | Large | Query a Parquet file on S3 without downloading it, and add functions of your own |

Medium is about as much as transactions or reading many files. Large is more than that.

## 1. A server

Several programs on one computer can share a database file. Programs on other computers cannot, and many small queries
each wait for all cores. `bloodyduck serve birds.bdb` answers both. It speaks the protocol of PostgreSQL, so that `psql`, drivers for most languages and
tools that draw charts can connect without anything new to install. It only listens to its own computer until it is told otherwise, and
then it wants a password.

**Done when** `psql` and a driver for Python can query and change a database, a hundred connections at a time, with the same answers as the shell.

## 2. Indexes and primary keys

Statistics already skip whole blocks, which is enough for totals. It does not help to find one row by a key that is in no order, and nothing stops
a key from being there twice. This brings `PRIMARY KEY`, `UNIQUE`, `CREATE INDEX`, and then `ON CONFLICT` and `MERGE`, which need them.

**Done when** finding a row by its key in a table of 60 million takes less than a millisecond, and importing into a table with a key at most twice
as long as without.

## 3. Files from the web, and extensions

`FROM 'https://.../sightings.parquet'` and `s3://`, reading only the columns and row groups that a query needs. Then a way to add functions
and file formats without changing BloodyDuck itself.

**Done when** a query for one column of a large Parquet file on S3 fetches little more than that column, and an example extension works in the
shell, in Python and in C.

## Along the way

- **Smaller gaps in the SQL.** They can be closed one at a time: `json_each()`, `list_zip()`, `format()`, `uuid()`, samples, `CHECK`, macros, sequences,
  schemas and `ATTACH`.
- **Safari, Firefox and a phone** for the web page. So far it has been tested in Chrome.
- **Speed.** Reading Parquet takes 1.2 times as long as in DuckDB and writing it 1.3 times. A query for one
  field of a struct in a Parquet file still reads all of its fields. Joins on `IS NOT DISTINCT FROM` compare every pair.
- **The Python package on PyPI,** so that `pip install bloodyduck` is enough.
- **The shell:** searching the history with Ctrl-R, and tables that line up with wide characters.
