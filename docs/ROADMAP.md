# Roadmap

What comes next, in order, and why. What works today is in the [SQL reference](SQL.md).

BloodyDuck answers all 22 TPC-H queries at about DuckDB's speed, there are programs to download for macOS and
Linux, and most of the SQL people type every day works. Files larger than memory can be imported, changed and
exported. What gets in the way now is text and nested data.

| | Step | Size | What you can do after it |
|---|---|---|---|
| 1 | [Regular expressions](#1-regular-expressions) | Medium | Clean up and search text |
| 2 | [Lists, structs and JSON](#2-lists-structs-and-json) | Large | Read nested Parquet and JSON files |
| 3 | [Use it from other programs](#3-use-it-from-other-programs) | Medium | Call it from C and Python |

Medium is about as much as transactions or reading many files, and large is several of those.

## 1. Regular expressions

`regexp_matches`, `regexp_replace`, `regexp_extract`, `SIMILAR TO` and `COLUMNS('...')`. Blood's library has
none, so this is an engine of our own. It takes time in proportion to the text, whatever the pattern, as RE2 does in
DuckDB. Look-ahead and back-references are left out for the same reason.

**Done when** random patterns give DuckDB's answers, and no pattern can make it hang.

## 2. Lists, structs and JSON

The largest step, as a column can then hold columns. It touches the storage, the file format, Parquet, sorting,
grouping and the shell. In parts that each work on their own:

1. `LIST` with `[1, 2]`, `list()`, `unnest()` and `string_split()`.
2. `STRUCT` with `{'a': 1}` and `s.a`.
3. Both in Parquet files, for reading and writing.
4. `read_json()`, once there are types to read it into.

**Done when** Parquet files with nested columns, from Spark and DuckDB, read the same in both.

## 3. Use it from other programs

A library with a small C interface: open, prepare with parameters, run, read the columns, close. Then a Python package on top, with results
as Arrow or pandas tables. Blood can build C libraries. This is late on purpose, since an interface is hard to
change once others use it. If somebody wants it earlier, it can move up.

## Along the way

- **Smaller gaps in the SQL.** Of 82 statements picked for likely gaps, DuckDB runs 80 and BloodyDuck 47, up from 7
  before views, pivots, recursion and the like were added. Lists, regular expressions and JSON are most of the rest. The
  others can be added one at a time: `(a, b) IN (...)`, `s[1]`, `format()`, `uuid()`, samples, `CHECK`, macros, sequences,
  schemas and `ATTACH`.
- **Safari, Firefox and a phone** for the web page. So far it has been tested in Chrome.
- **Speed.** On average a TPC-H query takes 1.04 times as long as in DuckDB. Q18 (1.7 times) and Q1 (1.5 times) are the
  worst, and both are about grouping. Reading Parquet takes 1.2 times as long and writing it 1.1 times.
- **DECIMAL with 38 digits**, which also gives exact sums of large numbers. It fits best before step 2.
- **Time zones, TIME and INTERVAL values**, when somebody needs them.
- **The shell:** searching the history with Ctrl-R, and tables that line up with wide characters.

## Not planned

- **Several programs writing one file at once**, or a server. It is a database inside one program.
- **Indexes and primary keys.** Statistics already skip most of the data in analytical queries.
- **Extensions**, and reading from S3 or the web.
