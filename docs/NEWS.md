# What's new

The newest version to install is **0.7**. The [releases](https://github.com/KartikBazzad/bloodyduck/releases) on GitHub have longer notes for each, and the [roadmap](ROADMAP.md) says what comes next.

## Coming with the next release

All of this works in a program that you [build from source](../README.md#work-on-it). On the website you can try everything but S3 and extensions, as a page has no files and no other programs.

- **[Primary keys, UNIQUE and indexes](SQL.md#keys-and-indexes)** find one row among 60 million in less than a millisecond, and refuse duplicates. `ON CONFLICT` and
  `MERGE` change the rows that are there already.
- **[Rules for tables](SQL.md#rules-and-numbers):** `CHECK`, foreign keys with `CASCADE`, and sequences with `SERIAL` and `IDENTITY`.
- **[Files from the web and from S3](SQL.md#files-from-the-web-and-from-s3)** can be read like those on your disk. Of a Parquet file, only the parts that a query needs are fetched.
- **[Schemas](SQL.md#schemas)** keep tables in groups, and **[`ATTACH`](SQL.md#several-database-files)** brings several database files into one query.
- **[Functions of your own](SQL.md#functions-of-your-own)** in SQL stay in the database, and **[extensions](EXTENSIONS.md)** in Python, C or any other language add functions and file formats.
- **`WITH`** can stand in front of `INSERT`, `UPDATE`, `DELETE` and `MERGE`.

Changed: NaN compares as in DuckDB, equal to itself and greater than all numbers. The server uses more of PostgreSQL's error codes.

0.7 and older cannot open a file that has an index, a key, a rule, a function or a schema in it.

## 0.7

*30 December 2026*

- **[Python](PYTHON.md):** the whole database inside your program, with pandas, Arrow and polars tables as results and in queries.
- **[C](C.md):** a library with a small header, parameters and Arrow results.
- **[A server](SERVER.md)** for `psql` and the PostgreSQL drivers of other languages, 100 connections at a time.
- **[Several programs](SQL.md#several-programs) on one file:** everyone can read at any time, and those who write take turns.
- **Types:** `MAP`, `BLOB`, `TIME`, `INTERVAL` and `TIMESTAMP WITH TIME ZONE`, and `DECIMAL` with all 38 digits.
- **Savepoints** take back a part of a transaction.
- **Faster grouping:** the 22 TPC-H queries went from 280 to 210 ms.

0.6 and older cannot open a file with a column of a new type, or a `DECIMAL` of more than 18 digits.

## 0.6

*29 December 2026*

- **[JSON files](GUIDE.md#json)** are tables, and can be written. There is a type [`JSON`](SQL.md#json), with `->`, `->>` and some 25 functions.
- **Lists and structs in Parquet files,** however deep they are nested.
- **Fixed:** `DISTINCT` and `GROUP BY` over columns with many NULLs could take minutes.

0.5 and older cannot open a file with a JSON column.

## 0.5

*29 December 2026*

- **[Structs](SQL.md#structs):** several values that belong together, each with a name.
- **Several columns at once,** as in `WHERE (species, day) IN (SELECT ...)`.
- **Fixed:** `NOT IN` with columns in the brackets could lose rows.

0.4 and older cannot open a file with a struct column.

## 0.4

*29 December 2026*

- **[Lists](SQL.md#lists),** with `list()` and `unnest()`, lambdas, and about 50 functions.
- **Text into lists,** with `string_split` and `regexp_extract_all`.

0.3 and older cannot open a file with a list column.

## 0.3

*29 December 2026*

- **Larger than memory:** imports, exports and results are worked on a part at a time.
- **Faster CSV:** all cores read a file together.
- **[Regular expressions](SQL.md#regular-expressions)** with DuckDB's syntax, and no pattern that can make them hang.

## 0.2

*29 December 2026*

- **Subqueries** that read the row they are in, `LATERAL` joins and `WITH RECURSIVE`.
- **`ROLLUP`, `PIVOT` and `UNPIVOT`, `ASOF` joins,** views, `ALTER TABLE`, `RETURNING` and `SUMMARIZE`.

0.1 cannot open a file with a view or a default value.

## 0.1

*28 December 2026*

- **The first version to download:** a database in one file, with transactions that survive a crash, and all 22 TPC-H queries.
- **Parquet and CSV files** are tables, one or thousands of them, read and written.
