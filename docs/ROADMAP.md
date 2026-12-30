# Roadmap

What comes next, in order, and why. What works today is in the [SQL reference](SQL.md).

BloodyDuck answers most of the 22 TPC-H queries faster than DuckDB, there are programs to download for macOS and
Linux, and most of the SQL people type every day works. Files larger than memory can be imported, changed and
exported. Regular expressions work too, and so do lists, structs, maps and JSON, also in files, and DECIMAL has all
its 38 digits. Binary data, times, intervals and time zones come out of Parquet files and DataFrames as they went in. Grouping is about as fast as in DuckDB. Programs in [Python](PYTHON.md) and [C](C.md) can use all of it, and query their own DataFrames and
Arrow tables. Several programs can work on the same database file at the same time, and a [server](SERVER.md) answers those on other computers that know PostgreSQL.
Primary keys and indexes find one row among 60 million in less than a millisecond, and refuse duplicates.

| | Step | Size | What you can do after it |
|---|---|---|---|
| 1 | [Files from the web, and extensions](#1-files-from-the-web-and-extensions) | Large | Query a Parquet file on S3 without downloading it, and add functions of your own |

Large is more than transactions or reading many files was.

## 1. Files from the web, and extensions

`FROM 'https://.../sightings.parquet'` and `s3://`, reading only the columns and row groups that a query needs. Then a way to add functions
and file formats without changing BloodyDuck itself.

**Done when** a query for one column of a large Parquet file on S3 fetches little more than that column, and an example extension works in the
shell, in Python and in C.

## Along the way

- **Smaller gaps in the SQL.** They can be closed one at a time: `json_each()`, `list_zip()`, `format()`, `uuid()`, samples, `CHECK`, foreign keys, macros, sequences
  and `SERIAL`, schemas and `ATTACH`.
- **Safari, Firefox and a phone** for the web page. So far it has been tested in Chrome.
- **The server:** TLS, and one wait for the disk for the commits of several clients.
- **Speed.** Reading Parquet takes 1.2 times as long as in DuckDB and writing it 1.3 times. A query for one
  field of a struct in a Parquet file still reads all of its fields. Joins on `IS NOT DISTINCT FROM` compare every pair. Importing into a table with a
  key takes 1.4 to 2.3 times as long as without.
- **The Python package on PyPI,** so that `pip install bloodyduck` is enough.
- **The shell:** searching the history with Ctrl-R, and tables that line up with wide characters.
