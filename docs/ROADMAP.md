# Roadmap

What comes next, in order, and why. What works today is in the [SQL reference](SQL.md).

BloodyDuck answers all 22 TPC-H queries at about DuckDB's speed. What keeps people from using it is something
else: there is no program to download, it has never run on Linux, and much of the SQL they type every day is
refused. So those come before new types and more speed.

| | Step | Size | What you can do after it |
|---|---|---|---|
| 1 | [Something to download](#1-something-to-download) | Medium | Use it without building it, also on Linux |
| 2 | [Everyday SQL](#2-everyday-sql) | Medium | Type what works in DuckDB, and mostly have it work |
| 3 | [Imports and results larger than memory](#3-imports-and-results-larger-than-memory) | Medium | Load and convert files of any size |
| 4 | [Regular expressions](#4-regular-expressions) | Medium | Clean up and search text |
| 5 | [Lists, structs and JSON](#5-lists-structs-and-json) | Large | Read nested Parquet and JSON files |
| 6 | [Use it from other programs](#6-use-it-from-other-programs) | Medium | Call it from C and Python |

Medium is about as much as transactions or reading many files, and large is several of those.

## 1. Something to download

- **Tests on every push**, on macOS and Linux. Today they only run by hand, on one Mac.
- **Linux**, on x86-64 and arm64. Blood supports both, but nobody has tried BloodyDuck there. Expect work in the
  shell, in memory mapping, and in how files are flushed to disk.
- **Version 0.1**, with programs for macOS and Linux to download from GitHub, and a promise that later versions
  read its database files.
- **Ctrl-C stops the query**, not the shell. Losing a session to a slow query is the worst thing about the shell
  today.
- **Safari, Firefox and a phone** for the web page.

**Done when** someone with a new Linux machine gets from the website to an answer without installing Blood.

## 2. Everyday SQL

Of 82 statements tried in both programs, DuckDB runs 80 and BloodyDuck 7. The list was picked for likely gaps,
so it says nothing about how much works, but it shows what to add. In this order, as most of the early ones need
only the parser and the binder:

1. **Short forms:** `ORDER BY ALL`, `* EXCLUDE`, `* REPLACE`, `UNION BY NAME`, `DISTINCT ON`, `LIMIT 10%`,
   `TRUNCATE`, `now()`, `current_date`, `random()`.
2. **Looking around:** `SUMMARIZE`, `EXPLAIN ANALYZE` with the time and rows of each step, `information_schema`.
3. **Totals:** `ROLLUP`, `CUBE`, `GROUPING SETS`, then `PIVOT` and `UNPIVOT`.
4. **Changing tables:** views, `ALTER TABLE`, temporary tables, `DEFAULT`, `RETURNING`. Views and defaults change
   the file format, so they come in one go.
5. **Statistics:** `corr`, `covar_*`, `regr_*`, `skewness`, `bit_and` and its kin, `approx_count_distinct`.
6. **Harder queries:** recursive CTEs, `ASOF` joins, and subqueries that can read the outer query anywhere.

**Done when** those things work and the random query test uses them.

## 3. Imports and results larger than memory

Sorts, joins and groups can already be larger than memory. What goes in and what comes out cannot.

- `COPY ... FROM` and `CREATE TABLE AS` write row groups to the file as they come, and still take effect at once
  or not at all.
- `COPY ... TO` writes row groups while the query runs. `PARTITION_BY` already writes a batch at a time.
- The shell shows the first rows of a large result without keeping the rest.

**Done when** a file four times the size of the memory limit can be imported, changed and exported.

## 4. Regular expressions

`regexp_matches`, `regexp_replace`, `regexp_extract`, `SIMILAR TO` and `COLUMNS('...')`. Blood's library has
none, so this is an engine of our own. It takes time in proportion to the text, whatever the pattern, as RE2 does in
DuckDB. Look-ahead and back-references are left out for the same reason.

**Done when** random patterns give DuckDB's answers, and no pattern can make it hang.

## 5. Lists, structs and JSON

The largest step, as a column can then hold columns. It touches the storage, the file format, Parquet, sorting,
grouping and the shell. In parts that each work on their own:

1. `LIST` with `[1, 2]`, `list()`, `unnest()` and `string_split()`.
2. `STRUCT` with `{'a': 1}` and `s.a`.
3. Both in Parquet files, for reading and writing.
4. `read_json()`, once there are types to read it into.

**Done when** Parquet files with nested columns, from Spark and DuckDB, read the same in both.

## 6. Use it from other programs

A library with a small C interface: open, run, read the columns, close. Then a Python package on top, with results
as Arrow or pandas tables. Blood can build C libraries. This is late on purpose, since an interface is hard to
change once others use it. If somebody wants it earlier, it can move up to follow step 1.

## Along the way

- **Speed.** On average a TPC-H query takes 1.02 times as long as in DuckDB. Q18 (1.6 times) and Q1 (1.5 times) are the
  worst, and both are about grouping. Reading Parquet takes 1.2 times as long and writing it 1.6 times.
- **DECIMAL with 38 digits**, which also gives exact sums of large numbers. It fits best before step 5.
- **Time zones, TIME and INTERVAL values**, when somebody needs them.
- **The shell:** searching the history with Ctrl-R, and tables that line up with wide characters.

## Not planned

- **Several programs writing one file at once**, or a server. It is a database inside one program.
- **Indexes and primary keys.** Statistics already skip most of the data in analytical queries.
- **Extensions**, and reading from S3 or the web.
