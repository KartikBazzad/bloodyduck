# Roadmap

What comes next, in order, and why. What works today is in the [SQL reference](SQL.md).

BloodyDuck answers most of the 22 TPC-H queries faster than DuckDB, there are programs to download for macOS and
Linux, and most of the SQL people type every day works. Files larger than memory can be imported, changed and
exported. Regular expressions work too, and so do lists, structs, maps and JSON, also in files, and DECIMAL has all
its 38 digits. Binary data, times, intervals and time zones come out of Parquet files and DataFrames as they went in. Grouping is about as fast as in DuckDB. Programs in [Python](PYTHON.md) and [C](C.md) can use all of it, and query their own DataFrames and
Arrow tables. Several programs can work on the same database file at the same time, and a [server](SERVER.md) answers those on other computers that know PostgreSQL.
Primary keys and indexes find one row among 60 million in less than a millisecond, and refuse duplicates. Files can be on a web server or in S3, and a
query fetches only the parts it needs. Functions can be written in SQL, and [extensions](EXTENSIONS.md) in Python, C and other languages add more of them, and file formats.

| | Step | Size | What you can do after it |
|---|---|---|---|
| 1 | [Rules for tables](#1-rules-for-tables) | Medium | Let the database number rows and refuse wrong values, also for tools that make their own tables |

## 1. Rules for tables

`CHECK`, sequences with `SERIAL` and `GENERATED ... AS IDENTITY`, and foreign keys. The server lets many programs in that were made for PostgreSQL,
and most of these create their tables with `SERIAL`, so today they stop at the first step. Keys and indexes, which foreign keys need, are there.

**Done when** SQLAlchemy creates and fills the tables of its tutorial through the server, and what breaks a rule is refused in the same cases as in DuckDB.

## Along the way

- **Smaller gaps in the SQL.** They can be closed one at a time: `json_each()`, `list_zip()`, `format()`, `uuid()`, samples, schemas and `ATTACH`.
- **Safari, Firefox and a phone** for the web page. So far it has been tested in Chrome.
- **Extensions:** aggregates, writing file formats, and functions from the same Python program without one of their own.
- **S3:** writing files there, and the same for the storage of Google and Cloudflare.
- **The server:** TLS, and one wait for the disk for the commits of several clients.
- **Speed.** Reading Parquet takes 1.2 times as long as in DuckDB and writing it 1.3 times. A query for one
  field of a struct in a Parquet file still reads all of its fields. Joins on `IS NOT DISTINCT FROM` compare every pair. Importing into a table with a
  key takes 1.4 to 2.3 times as long as without.
- **The Python package on PyPI,** so that `pip install bloodyduck` is enough.
- **The shell:** searching the history with Ctrl-R, and tables that line up with wide characters.
