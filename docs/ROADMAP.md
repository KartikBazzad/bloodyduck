# Roadmap

What comes next, in order, and why. What works today is in the [SQL reference](SQL.md).

BloodyDuck answers most of the 22 TPC-H queries faster than DuckDB, there are programs to download for macOS and
Linux, and most of the SQL people type every day works. Files larger than memory can be imported, changed and
exported. Regular expressions work too, and so do lists, structs, maps and JSON, also in files, and DECIMAL has all
its 38 digits. Binary data, times, intervals and time zones come out of Parquet files and DataFrames as they went in. Grouping is about as fast as in DuckDB. Programs in [Python](PYTHON.md) and [C](C.md) can use all of it, and query their own DataFrames and
Arrow tables. Several programs can work on the same database file at the same time, and a [server](SERVER.md) answers those on other computers that know PostgreSQL.
Primary keys and indexes find one row among 60 million in less than a millisecond, and refuse duplicates. Files can be on a web server or in S3, and a
query fetches only the parts it needs. Tables number their rows and refuse wrong ones, with `SERIAL`, `CHECK` and foreign keys. Functions can be written in SQL, and [extensions](EXTENSIONS.md) in Python, C and other languages add more of them, and file formats.

| | Step | Size | What you can do after it |
|---|---|---|---|
| 1 | [Schemas and ATTACH](#1-schemas-and-attach) | Medium | Keep tables in groups, and use several database files in one query |

## 1. Schemas and ATTACH

`CREATE SCHEMA raw`, `select * from raw.birds`, and `ATTACH 'last_year.bdb'` to join its tables with those of today or copy them over. Of what people write for
DuckDB, this is the largest part that still stops at once: dbt and many tools for the server put their tables into schemas of their own. All tables are in
`main` today, and a program has one file.

**Done when** the same script with schemas and two files gives the same tables as in DuckDB, a file can be attached while other programs write to it,
and a commit that changes one file never leaves it half done.

## Along the way

- **Smaller gaps in the SQL.** They can be closed one at a time: `json_each()`, `list_zip()`, `format()`, `uuid()`, samples, and generated columns.
- **Safari, Firefox and a phone** for the web page. So far it has been tested in Chrome.
- **Extensions:** aggregates, writing file formats, and functions from the same Python program without one of their own.
- **S3:** writing files there, and the same for the storage of Google and Cloudflare.
- **The server:** TLS, and one wait for the disk for the commits of several clients.
- **Speed.** Reading Parquet takes 1.2 times as long as in DuckDB and writing it 1.3 times. A query for one
  field of a struct in a Parquet file still reads all of its fields. Joins on `IS NOT DISTINCT FROM` compare every pair. Importing into a table with a
  key takes 1.4 to 2.3 times as long as without.
- **The Python package on PyPI,** so that `pip install bloodyduck` is enough.
- **The shell:** searching the history with Ctrl-R, and tables that line up with wide characters.
