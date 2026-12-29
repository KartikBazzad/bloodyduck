# Roadmap

What comes next, in order, and why. What works today is in the [SQL reference](SQL.md).

BloodyDuck answers all 22 TPC-H queries at about DuckDB's speed, there are programs to download for macOS and
Linux, and most of the SQL people type every day works. Files larger than memory can be imported, changed and
exported. Regular expressions work too, and so do lists and structs, also in Parquet files.
What gets in the way now is JSON, the other common form of nested data.

| | Step | Size | What you can do after it |
|---|---|---|---|
| 1 | [JSON files](#1-json-files) | Medium | Query JSON files as they are |
| 2 | [Use it from other programs](#2-use-it-from-other-programs) | Medium | Call it from C and Python |

Medium is about as much as transactions or reading many files.

## 1. JSON files

`read_json()` and `from 'x.json'`, for files with one array or with one object per line. The types come from
the first rows, as for CSV: objects become structs and arrays become lists, which now exist everywhere else. Then
`copy ... to 'x.json'`, and functions such as `json_extract()` for JSON inside a column of text.

**Done when** JSON files, also many at once and larger than memory, read the same as in DuckDB.

## 2. Use it from other programs

A library with a small C interface: open, prepare with parameters, run, read the columns, close. Then a Python package on top, with results
as Arrow or pandas tables. Blood can build C libraries. This is late on purpose, since an interface is hard to
change once others use it. If somebody wants it earlier, it can move up.

## Along the way

- **Smaller gaps in the SQL.** Of 82 statements picked for likely gaps, DuckDB runs 80. BloodyDuck ran 47 before regular
  expressions, lists and structs were added. JSON is most of the rest. The
  others can be added one at a time: maps, `list_zip()`, `format()`, `uuid()`, samples, `CHECK`, macros, sequences,
  schemas and `ATTACH`.
- **Safari, Firefox and a phone** for the web page. So far it has been tested in Chrome.
- **Speed.** On average a TPC-H query takes 1.05 times as long as in DuckDB. Q18 (1.8 times) and Q1 (1.4 times) are the
  worst, and both are about grouping. Reading Parquet takes 1.2 times as long and writing it 1.3 times. A query for one
  field of a struct in a Parquet file still reads all of its fields.
- **DECIMAL with 38 digits**, which also gives exact sums of large numbers. Lists and structs already have room for it.
- **Time zones, TIME and INTERVAL values**, when somebody needs them.
- **The shell:** searching the history with Ctrl-R, and tables that line up with wide characters.

## Not planned

- **Several programs writing one file at once**, or a server. It is a database inside one program.
- **Indexes and primary keys.** Statistics already skip most of the data in analytical queries.
- **Extensions**, and reading from S3 or the web.
